"""Live air quality, weather, wind, and safe fallback provider."""

from __future__ import annotations

from datetime import datetime, timezone
import asyncio
import logging
from typing import Dict, List, Optional, Tuple
import httpx

from backend.schemas import AirQualityContext, HourlyPoint, LanguageCode

logger = logging.getLogger(__name__)


# Preset cities ensure instant resolution offline or when geocoding throttles.
CITY_PRESETS: Dict[str, Tuple[float, float, int]] = {
    "delhi": (28.6139, 77.2090, 285),
    "new delhi": (28.6139, 77.2090, 285),
    "noida": (28.5355, 77.3910, 270),
    "gurugram": (28.4595, 77.0266, 260),
    "gurgaon": (28.4595, 77.0266, 260),
    "ghaziabad": (28.6692, 77.4538, 295),
    "mumbai": (19.0760, 72.8777, 132),
    "bengaluru": (12.9716, 77.5946, 84),
    "bangalore": (12.9716, 77.5946, 84),
    "kolkata": (22.5726, 88.3639, 178),
    "lucknow": (26.8467, 80.9462, 235),
    "patna": (25.5941, 85.1376, 245),
    "lahore": (31.5204, 74.3587, 290),
    "london": (51.5072, -0.1276, 48),
    "los angeles": (34.0522, -118.2437, 92),
    "beijing": (39.9042, 116.4074, 145),
}


def pm25_to_us_aqi(pm25: float) -> int:
    """Convert 24h-equivalent PM2.5 (µg/m³) to US EPA 2024 AQI scale."""
    c = max(0.0, round(pm25, 1))
    breakpoints = [
        (0.0, 9.0, 0, 50),
        (9.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 125.4, 151, 200),
        (125.5, 225.4, 201, 300),
        (225.5, 325.4, 301, 400),
        (325.5, 500.4, 401, 500),
    ]
    for c_low, c_high, i_low, i_high in breakpoints:
        if c <= c_high:
            return round(((i_high - i_low) / (c_high - c_low)) * (c - c_low) + i_low)
    return 500


def pm10_to_us_aqi(pm10: float) -> int:
    """Convert PM10 (µg/m³) to US EPA AQI scale."""
    c = max(0.0, round(pm10))
    breakpoints = [
        (0, 54, 0, 50),
        (55, 154, 51, 100),
        (155, 254, 101, 150),
        (255, 354, 151, 200),
        (355, 424, 201, 300),
        (425, 504, 301, 400),
        (505, 604, 401, 500),
    ]
    for c_low, c_high, i_low, i_high in breakpoints:
        if c <= c_high:
            return round(((i_high - i_low) / max(1, c_high - c_low)) * (c - c_low) + i_low)
    return 500


def classify_aqi_band(aqi: int, language: LanguageCode = "en") -> Tuple[str, str, str, str]:
    """Return (band_en, band_local, color_token, plain_language_meaning)."""
    if aqi <= 50:
        band_en = "Good"
        token = "good"
        if language == "hi":
            local = "अच्छी (Good · CPCB: Good)"
            meaning = "हवा साफ है। बाहर टहलने, खेलने और खिड़कियाँ खोलकर वेंटिलेशन करने के लिए सुरक्षित समय है।"
        else:
            local = "Good (CPCB: Good)"
            meaning = "Air is clean with little risk. It is safe for outdoor play, exercise, and opening windows."
    elif aqi <= 100:
        band_en = "Moderate"
        token = "moderate"
        if language == "hi":
            local = "संतोषजनक / मध्यम (Moderate)"
            meaning = "ज्यादातर लोगों के लिए ठीक है, लेकिन अस्थमा या दिल के मरीजों को भारी कसरत से हल्की परेशानी हो सकती है।"
        else:
            local = "Moderate (CPCB: Satisfactory)"
            meaning = "Air is acceptable for most people, though very sensitive individuals (asthma, COPD) may notice mild irritation."
    elif aqi <= 150:
        band_en = "Unhealthy for Sensitive Groups"
        token = "usg"
        if language == "hi":
            local = "संवेदनशील लोगों के लिए अस्वस्थ (CPCB: Moderate)"
            meaning = "बच्चों, बुजुर्गों, गर्भवती महिलाओं और अस्थमा/दिल के मरीजों को बाहर भारी गतिविधि कम करनी चाहिए।"
        else:
            local = "Unhealthy for Sensitive Groups (CPCB: Moderate)"
            meaning = "Children, older adults, pregnant people, and anyone with asthma or heart issues should cut back long outdoor exertion."
    elif aqi <= 200:
        band_en = "Unhealthy"
        token = "unhealthy"
        if language == "hi":
            local = "अस्वस्थ (Unhealthy · CPCB: Poor)"
            meaning = "आज की हवा सभी की सेहत पर असर डाल सकती है। बाहर कम निकलें, N95/FFP2 मास्क पहनें, और खिड़कियाँ बंद रखें।"
        else:
            local = "Unhealthy (CPCB: Poor)"
            meaning = "Everyone may feel throat or breathing irritation today. Move exercise indoors and wear a well-fitted N95/FFP2 mask outside."
    elif aqi <= 300:
        band_en = "Very Unhealthy"
        token = "very_unhealthy"
        if language == "hi":
            local = "बहुत अस्वस्थ (Very Unhealthy · CPCB: Very Poor)"
            meaning = "सर्दियों का स्मॉग गहरा है। बच्चों और बुजुर्गों को घर के अंदर रखें, बाहर N95 मास्क पहनें और धुआँ न फैलाएँ।"
        else:
            local = "Very Unhealthy (CPCB: Very Poor)"
            meaning = "Winter smog is thick today. Keep children and sensitive members indoors during peaks and use a snug N95/FFP2 outside."
    else:
        band_en = "Hazardous"
        token = "hazardous"
        if language == "hi":
            local = "खतरनाक / गंभीर (Hazardous · CPCB: Severe)"
            meaning = "हवा गंभीर रूप से प्रदूषित है। अनावश्यक बाहर जाना टालें, घर की दरारें बंद करें और स्वच्छ हवा वाले कमरे में रहें।"
        else:
            local = "Hazardous (CPCB: Severe)"
            meaning = "Health warning level: avoid non-essential outdoor activity, seal indoor gaps, and protect sensitive family members."
    return band_en, local, token, meaning


def degrees_to_cardinal(deg: Optional[float]) -> str:
    if deg is None:
        return "Calm"
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = round((deg % 360) / 45) % 8
    return dirs[idx]


def compute_inversion_risk(temp_c: float, wind_kmh: float, humidity_pct: float) -> str:
    """Estimate winter temperature inversion trapping risk from meteorology."""
    if wind_kmh < 8 and temp_c <= 20 and humidity_pct >= 55:
        return "High"
    if wind_kmh < 13 and temp_c <= 24:
        return "Moderate"
    return "Low"


async def resolve_coordinates(
    city: str,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
) -> Tuple[str, float, float]:
    """Resolve city name to coordinates using explicit coords, Open-Meteo geocoding, or presets."""
    clean_city = city.strip()
    if latitude is not None and longitude is not None:
        return clean_city, latitude, longitude

    preset = CITY_PRESETS.get(clean_city.lower())
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": clean_city, "count": 1, "language": "en", "format": "json"},
            )
            if resp.status_code == 200:
                results = resp.json().get("results") or []
                if results:
                    top = results[0]
                    resolved_name = top.get("name") or clean_city
                    return resolved_name, float(top["latitude"]), float(top["longitude"])
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        logger.info("Geocoding fallback for %s (%s)", clean_city, type(exc).__name__)

    if preset:
        return clean_city, preset[0], preset[1]
    # Fallback default (Delhi winter coordinates) if city cannot be geocoded offline
    return clean_city, 28.6139, 77.2090


def build_safe_fallback_context(
    city: str,
    neighborhood: Optional[str],
    latitude: float,
    longitude: float,
    language: LanguageCode,
    reason: str,
) -> AirQualityContext:
    """Return a conservative winter-smog fallback when live APIs fail."""
    preset = CITY_PRESETS.get(city.strip().lower())
    fallback_aqi = preset[2] if preset else 210
    pm25 = round(fallback_aqi * 0.52, 1)
    pm10 = round(pm25 * 1.65, 1)
    band_en, band_local, token, meaning = classify_aqi_band(fallback_aqi, language)
    hourly = [
        HourlyPoint(time="07:00", pm25=round(pm25 * 1.22, 1), aqi=min(480, round(fallback_aqi * 1.12))),
        HourlyPoint(time="10:00", pm25=round(pm25 * 1.05, 1), aqi=fallback_aqi),
        HourlyPoint(time="14:00", pm25=round(pm25 * 0.74, 1), aqi=max(55, round(fallback_aqi * 0.78))),
        HourlyPoint(time="19:00", pm25=round(pm25 * 1.18, 1), aqi=min(480, round(fallback_aqi * 1.10))),
    ]
    return AirQualityContext(
        city=city,
        neighborhood=neighborhood,
        latitude=latitude,
        longitude=longitude,
        aqi=fallback_aqi,
        aqi_band=band_en,  # type: ignore[arg-type]
        aqi_band_local=band_local,
        band_meaning=meaning,
        color_token=token,  # type: ignore[arg-type]
        main_pollutant="PM2.5",
        pm25_ugm3=pm25,
        pm10_ugm3=pm10,
        who_pm25_ratio=round(pm25 / 15.0, 1),
        temperature_c=14.0,
        humidity_pct=72.0,
        wind_kmh=5.5,
        wind_direction="NW",
        inversion_risk="High",
        hourly_outlook=hourly,
        source="Safe Offline Winter Smog Estimate (Live API unavailable)",
        is_fallback=True,
        fallback_reason=reason,
        fetched_at=datetime.now(timezone.utc).isoformat(),
    )


async def fetch_waqi_override(city: str, lat: float, lon: float, waqi_token: str) -> Optional[dict]:
    """Optionally enrich with nearest WAQI monitoring station if WAQI_TOKEN is configured."""
    if not waqi_token:
        return None
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            url = f"https://api.waqi.info/feed/geo:{lat};{lon}/"
            resp = await client.get(url, params={"token": waqi_token})
            if resp.status_code == 200:
                payload = resp.json()
                if payload.get("status") == "ok":
                    data = payload["data"]
                    iaqi = data.get("iaqi", {})
                    return {
                        "aqi": int(data.get("aqi", 0) or 0),
                        "pm25": float(iaqi.get("pm25", {}).get("v", 0) or 0),
                        "pm10": float(iaqi.get("pm10", {}).get("v", 0) or 0),
                        "station": data.get("city", {}).get("name", city),
                    }
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        logger.warning("WAQI lookup skipped (%s)", type(exc).__name__)
        return None
    return None


async def fetch_live_air_quality(
    city: str,
    neighborhood: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    language: LanguageCode = "en",
    waqi_token: str = "",
) -> AirQualityContext:
    """Fetch live air quality + meteorology from Open-Meteo (and optional WAQI), with safe fallback."""
    resolved_city, lat, lon = await resolve_coordinates(city, latitude, longitude)

    try:
        async with httpx.AsyncClient(timeout=7.0) as client:
            aq_req = client.get(
                "https://air-quality-api.open-meteo.com/v1/air-quality",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "pm10,pm2_5,us_aqi",
                    "hourly": "pm2_5,us_aqi",
                    "forecast_days": 1,
                    "timezone": "auto",
                },
            )
            wx_req = client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m",
                    "timezone": "auto",
                },
            )
            aq_resp, wx_resp = await asyncio.gather(aq_req, wx_req)

        if aq_resp.status_code != 200 or wx_resp.status_code != 200:
            return build_safe_fallback_context(
                resolved_city,
                neighborhood,
                lat,
                lon,
                language,
                f"Upstream API returned status {aq_resp.status_code}/{wx_resp.status_code}",
            )

        aq_data = aq_resp.json()
        wx_data = wx_resp.json()
        cur_aq = aq_data.get("current", {})
        cur_wx = wx_data.get("current", {})

        pm25 = float(cur_aq.get("pm2_5") or 0.0)
        pm10 = float(cur_aq.get("pm10") or 0.0)
        api_aqi = int(cur_aq.get("us_aqi") or 0)
        calc_aqi = max(api_aqi, pm25_to_us_aqi(pm25), pm10_to_us_aqi(pm10))
        source_label = "Open-Meteo Air Quality & Weather (CAMS/ECMWF)"

        waqi = await fetch_waqi_override(resolved_city, lat, lon, waqi_token)
        if waqi and waqi["aqi"] > 0:
            calc_aqi = waqi["aqi"]
            if waqi["pm25"] > 0:
                pm25 = waqi["pm25"]
            if waqi["pm10"] > 0:
                pm10 = waqi["pm10"]
            source_label = f"WAQI Station ({waqi['station']}) + Open-Meteo Weather"

        temp_c = float(cur_wx.get("temperature_2m") or 18.0)
        humidity = float(cur_wx.get("relative_humidity_2m") or 60.0)
        wind_kmh = float(cur_wx.get("wind_speed_10m") or 7.0)
        wind_dir = degrees_to_cardinal(cur_wx.get("wind_direction_10m"))

        main_pollutant = "PM2.5" if pm25_to_us_aqi(pm25) >= pm10_to_us_aqi(pm10) else "PM10"
        band_en, band_local, token, meaning = classify_aqi_band(calc_aqi, language)
        inversion = compute_inversion_risk(temp_c, wind_kmh, humidity)

        hourly_raw = aq_data.get("hourly", {})
        times: List[str] = hourly_raw.get("time") or []
        pms: List[Optional[float]] = hourly_raw.get("pm2_5") or []
        aqis: List[Optional[int]] = hourly_raw.get("us_aqi") or []
        hourly_points: List[HourlyPoint] = []
        # Sample 6 representative points across the day (06:00, 09:00, 13:00, 16:00, 19:00, 22:00)
        for idx in (6, 9, 13, 16, 19, 22):
            if idx < len(times):
                t_str = times[idx].split("T")[-1][:5]
                p_val = float(pms[idx] or pm25)
                a_val = int(aqis[idx] or pm25_to_us_aqi(p_val))
                hourly_points.append(HourlyPoint(time=t_str, pm25=round(p_val, 1), aqi=a_val))

        return AirQualityContext(
            city=resolved_city,
            neighborhood=neighborhood,
            latitude=lat,
            longitude=lon,
            aqi=calc_aqi,
            aqi_band=band_en,  # type: ignore[arg-type]
            aqi_band_local=band_local,
            band_meaning=meaning,
            color_token=token,  # type: ignore[arg-type]
            main_pollutant=main_pollutant,
            pm25_ugm3=round(pm25, 1),
            pm10_ugm3=round(pm10, 1),
            who_pm25_ratio=round(pm25 / 15.0, 1) if pm25 > 0 else 0.0,
            temperature_c=round(temp_c, 1),
            humidity_pct=round(humidity, 0),
            wind_kmh=round(wind_kmh, 1),
            wind_direction=wind_dir,
            inversion_risk=inversion,  # type: ignore[arg-type]
            hourly_outlook=hourly_points,
            source=source_label,
            is_fallback=False,
            fetched_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as exc:
        return build_safe_fallback_context(
            resolved_city,
            neighborhood,
            lat,
            lon,
            language,
            f"Live weather/AQI lookup failed ({type(exc).__name__}); using conservative winter smog estimate.",
        )
