window.CLEANAIR_PERSONAS = [
  {
    id: "asthma_family",
    label_en: "Family + Asthmatic Child (Delhi)",
    label_hi: "परिवार + अस्थमा बच्चा (दिल्ली)",
    profile: {
      city: "Delhi",
      neighborhood: "Rohini",
      household_size: 4,
      age_groups: ["school_child", "adult"],
      health_conditions: ["asthma"],
      home_type: "apartment",
      ventilation: "single_side_windows",
      windows_sealing: "some_gaps",
      kitchen_type: "enclosed_with_exhaust",
      commute_mode: "public_transit",
      daily_schedule: {
        morning_leave: "07:30",
        school_run: true,
        evening_return: "18:30",
        outdoor_exercise_habit: "morning"
      },
      budget_level: "low",
      cooking_fuel: "lpg_or_png",
      language: "en",
      consent_store_locally: true
    }
  },
  {
    id: "elderly_couple",
    label_en: "Elderly Couple in Apartment (Noida)",
    label_hi: "बुजुर्ग दंपत्ति अपार्टमेंट में (नोएडा)",
    profile: {
      city: "Noida",
      neighborhood: "Sector 62",
      household_size: 2,
      age_groups: ["senior"],
      health_conditions: ["heart_condition", "copd"],
      home_type: "apartment",
      ventilation: "cross_ventilation",
      windows_sealing: "well_sealed",
      kitchen_type: "enclosed_with_exhaust",
      commute_mode: "work_from_home",
      daily_schedule: {
        morning_leave: "09:30",
        school_run: false,
        evening_return: "17:00",
        outdoor_exercise_habit: "morning"
      },
      budget_level: "moderate",
      cooking_fuel: "lpg_or_png",
      language: "en",
      consent_store_locally: true
    }
  },
  {
    id: "low_income_biomass",
    label_en: "Low-Income Firewood/Coal Home (Lucknow)",
    label_hi: "कम आय व लकड़ी/कोयला चूल्हा घर (लखनऊ)",
    profile: {
      city: "Lucknow",
      neighborhood: "Alambagh",
      household_size: 6,
      age_groups: ["infant_toddler", "school_child", "adult", "senior"],
      health_conditions: ["pregnancy", "allergies"],
      home_type: "shared_room_or_informal",
      ventilation: "poor_or_sealed",
      windows_sealing: "drafty_or_unsealed",
      kitchen_type: "enclosed_no_exhaust",
      commute_mode: "two_wheeler",
      daily_schedule: {
        morning_leave: "07:00",
        school_run: true,
        evening_return: "20:00",
        outdoor_exercise_habit: "none"
      },
      budget_level: "free",
      cooking_fuel: "firewood_coal_biomass",
      language: "en",
      consent_store_locally: true
    }
  }
];
