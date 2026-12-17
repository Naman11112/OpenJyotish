/* OpenJyotish Web Edition — English/Hindi UI strings and label maps (no dependencies). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.OJ_I18N = factory();
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var EN = {
    skipLink: 'Skip to content',
    appTitle: 'OpenJyotish',
    appTagline: 'Vedic astrology dashboard',
    langLabel: 'Language',
    themeToggle: 'Toggle dark mode',
    resultsLabel: 'Chart results',
    formTitle: 'Birth details',
    formSubtitle: 'Enter the birth date, time and place.',
    nameLabel: 'Name (optional)',
    namePlaceholder: 'e.g. Aarav Sharma',
    dateLabel: 'Date of birth',
    timeLabel: 'Time of birth',
    timeHint: '24-hour local time',
    placeLabel: 'Birth place',
    placePlaceholder: 'Start typing a city…',
    placeHint: 'Search the built-in city atlas (34,000+ places).',
    advancedToggle: 'Advanced: coordinates & timezone',
    latLabel: 'Latitude',
    lonLabel: 'Longitude',
    tzLabel: 'Timezone',
    tzPlaceholder: 'Asia/Kolkata or +05:30',
    advancedHint: 'If latitude and longitude are filled, they override the place lookup. Timezone is required with manual coordinates.',
    ayanamsaLabel: 'Ayanamsa',
    nodesLabel: 'Lunar nodes',
    nodesMean: 'Mean node',
    nodesTrue: 'True node',
    submit: 'Generate chart',
    submitLoading: 'Calculating…',
    example: 'Try example',
    formNote: 'Calculations run on the server using Swiss Ephemeris. Nothing is stored.',
    loading: 'Calculating your chart…',
    welcomeTitle: 'Your Vedic chart, in one place',
    welcomeText: 'Enter your birth details to generate a complete chart with planetary positions, North & South Indian charts, Navamsa, Vimshottari Dasha and Panchang.',
    feature1: 'Rasi & Navamsa charts (North and South Indian styles)',
    feature2: 'Planetary positions, nakshatras and dignities',
    feature3: 'Houses, zodiac signs and their lords',
    feature4: 'Vimshottari Mahadasha & Antardasha timeline',
    feature5: 'Birth-day Panchang: tithi, nakshatra, yoga, karana and timings',
    summaryTitle: 'Chart summary',
    chartsTitle: 'Charts',
    chartsSubtitle: 'Rasi (D-1) and Navamsa (D-9) — switch chart style.',
    chartStyle: 'Chart style',
    north: 'North Indian',
    south: 'South Indian',
    rasiTitle: 'Rasi chart (D-1)',
    navamsaTitle: 'Navamsa chart (D-9)',
    planetsTitle: 'Planetary positions',
    colPlanet: 'Planet',
    colSign: 'Rasi',
    colDegree: 'Degree',
    colHouse: 'House',
    colNakshatra: 'Nakshatra',
    colDignity: 'Dignity',
    housesTitle: 'Houses & zodiac signs',
    dashaTitle: 'Vimshottari Dasha',
    dashaSubtitle: "120-year cycle seeded from the Moon's nakshatra.",
    panchangaTitle: 'Panchang (birth day)',
    metaLabel: 'Calculation details',
    footerNote: 'OpenJyotish web edition · Calculations by the upstream jhora engines · Licensed GPL-3.0',

    errorRequired: 'Please fill in the birth date, time and place.',
    errorDate: 'Please choose a valid birth date (year 1800–2399).',
    errorTime: 'Please enter a valid birth time.',
    errorLatLon: 'Please fill both latitude and longitude, or provide a place name.',
    errorTzRequired: 'Timezone is required when latitude and longitude are supplied.',
    errorCoordRange: 'Latitude must be between −90 and 90 and longitude between −180 and 180.',
    errorPlaceNotFound: 'Place not found in the city atlas. Try another city, or enter latitude, longitude and timezone under Advanced.',
    errorInvalidTz: 'Enter a valid IANA timezone (e.g. Asia/Kolkata) or UTC offset (e.g. +05:30).',
    errorNetwork: 'Could not reach the server. Check your connection and try again.',
    errorGeneric: 'The chart could not be calculated. Check the details and try again.',
    chartReady: 'Chart generated for {place}.',

    suggestionEmpty: 'No matching places found',
    summaryLagnaLabel: 'Lagna (Ascendant)',
    summaryMoonLabel: 'Moon',
    summarySunLabel: 'Sun',
    summaryDashaLabel: 'Current Dasha',
    summaryNoDasha: 'Not available',
    summaryNakshatraPada: '{nakshatra} · pada {pada}',
    padaShort: 'pada {pada}',
    retroTitle: 'Retrograde',
    summaryLord: 'Lord {lord}',
    summaryDashaAsOf: 'As of {date}',
    summaryDashaUntil: 'until {date}',

    chartAriaRasi: 'Rasi chart (D-1)',
    chartAriaNavamsa: 'Navamsa chart (D-9)',
    chartLegend: 'Numbers 1–12 are zodiac signs (1 = Aries … 12 = Pisces); La marks the ascendant. Planet codes: Su, Mo, Ma, Me, Ju, Ve, Sa, Ra, Ke. Full degrees are in the table below.',
    centerRasi: 'Rasi',
    centerNavamsa: 'Navamsa',
    southSubRasi: 'SOUTH INDIAN · D-1',
    southSubNavamsa: 'SOUTH INDIAN · D-9',

    dashaCurrent: 'Current period',
    dashaMahadasha: 'Mahadasha',
    dashaAntardasha: 'Antardasha',
    dashaAsOf: 'As of {date}',
    dashaUntil: 'until {date}',
    colPeriod: 'Period',
    colStart: 'Start',
    colEnd: 'End',
    colYears: 'Years',
    yearsShort: '{n} yrs',
    badgeCurrent: 'Current',
    houseLabel: 'House {n}',
    houseLord: 'Lord {lord}',
    lagnaBadge: 'Lagna',

    panchangaTithi: 'Tithi',
    panchangaPaksha: 'Paksha',
    panchangaNakshatra: 'Nakshatra',
    panchangaYoga: 'Yoga',
    panchangaKarana: 'Karana',
    panchangaMoonSign: 'Moon sign',
    panchangaSunrise: 'Sunrise',
    panchangaSunset: 'Sunset',
    panchangaRahuKalam: 'Rahu Kalam',
    panchangaGulikaKalam: 'Gulika Kalam',
    panchangaYamaGandam: 'Yama Gandam',
    panchangaVarjya: 'Varjya',
    panchangaDurmuhurta: 'Durmuhurta',
    panchangaUnavailable: 'Panchang could not be computed for this birth date.',

    metaName: 'Name',
    metaAyanamsa: 'Ayanamsa',
    metaAyanamsaValue: 'value {v}°',
    metaNodes: 'Nodes',
    metaNodeMean: 'Mean',
    metaNodeTrue: 'True',
    metaHouseSystem: 'House system',
    metaJulianDay: 'Julian day',
    metaTimezone: 'Timezone',
    metaEphemeris: 'Ephemeris',
    metaSwiss: 'Swiss Ephemeris files',
    metaMoshier: 'Moshier fallback (Swiss files unavailable)',
    metaCoordinates: '{lat}°, {lon}°',

    appTitleChat: 'OpenJyotish',
    appTaglineChat: 'Vedic astrology assistant',
    newChat: 'New chat',
    openHistory: 'Open conversation history',
    closeHistory: 'Close history',
    birthDetails: 'Birth details',
    conversations: 'Conversations',
    historyLabel: 'Saved conversations',
    noConversations: 'No conversations yet.',
    clearAll: 'Clear all conversations',
    clearAllConfirm: 'Delete all saved conversations? This cannot be undone.',
    clearAllDone: 'All saved conversations were deleted.',
    deleteConversation: 'Delete conversation',
    deleteConfirm: 'Delete this conversation?',
    renameConversation: 'Rename conversation',
    renamePrompt: 'New conversation title',
    chatWelcomeTitle: 'Ask your Vedic astrology question',
    chatWelcomeText: 'Share birth details in chat (for example, 1970-04-04 23:18 Chennai) or open Birth details for precise calculations.',
    chatPlaceholder: 'Message OpenJyotish…',
    chatInputLabel: 'Message',
    chatSend: 'Send',
    chatSending: 'Sending…',
    chatStop: 'Stop',
    chatHint: 'Enter to send · Shift+Enter for a new line',
    chatThinking: 'Calculating…',
    chatErrorEmpty: 'Type a message first.',
    chatErrorTooLong: 'Message is too long (max 4000 characters).',
    chatErrorNetwork: 'Could not reach the server. Check your connection and try again.',
    chatErrorGeneric: 'Something went wrong. Please try again.',
    chatStopped: 'Generation stopped.',
    chatCopy: 'Copy',
    chatCopied: 'Copied',
    chatRegenerate: 'Regenerate',
    chatYou: 'You',
    chatAssistant: 'OpenJyotish',
    chatRuleBased: 'Rule-based assistant · jhora engines',
    chatSuggestion1: 'Generate my Kundli',
    chatSuggestion2: 'Moon sign',
    chatSuggestion3: 'Vimshottari Dasha',
    chatSuggestion4: 'Panchang',
    chatSuggestionCompare: 'Compare two charts',
    birthTitle: 'Birth details',
    birthHint: 'Used for chart calculations. Nothing is saved unless you allow it below.',
    birthName: 'Name (optional)',
    birthDate: 'Birth date',
    birthTime: 'Birth time (24-hour)',
    birthPlace: 'Birth place',
    birthLat: 'Latitude (optional)',
    birthLon: 'Longitude (optional)',
    birthTz: 'Timezone (with coordinates)',
    birthRemember: 'Remember these birth details for this conversation',
    birthRememberHint: 'Consent is optional. You can forget saved birth details from this dialog at any time.',
    birthSave: 'Use these details',
    birthCancel: 'Cancel',
    birthClear: 'Forget saved details',
    birthSaved: 'Birth details are attached to this chat.',
    birthForgotten: 'Saved birth details were removed.',
    birthRequired: 'Enter a birth date, time and place (or coordinates with timezone).',
    chartCardTitle: 'Calculated chart',
    chartLagna: 'Lagna',
    chartMoon: 'Moon',
    chartSun: 'Sun',
    chartDasha: 'Current dasha',
    chartNavamsa: 'Navamsa Lagna',
    chartPanchang: 'Panchang',
    chartTithi: 'Tithi',
    chartNakshatra: 'Nakshatra',
    chartOpenDetails: 'View planetary positions',
    chatExplanation: 'About this calculation',
    chatCopyFailed: 'Copy failed',
    chatHistoryLoaded: 'Conversation loaded.',
    chatUntitled: 'New chat'
  };

  var HI = {
    skipLink: 'मुख्य सामग्री पर जाएँ',
    appTitle: 'OpenJyotish',
    appTagline: 'वैदिक ज्योतिष डैशबोर्ड',
    langLabel: 'भाषा',
    themeToggle: 'डार्क मोड बदलें',
    resultsLabel: 'कुंडली परिणाम',
    formTitle: 'जन्म विवरण',
    formSubtitle: 'जन्म तिथि, समय और स्थान दर्ज करें।',
    nameLabel: 'नाम (वैकल्पिक)',
    namePlaceholder: 'जैसे आरव शर्मा',
    dateLabel: 'जन्म तिथि',
    timeLabel: 'जन्म समय',
    timeHint: '24-घंटे का स्थानीय समय',
    placeLabel: 'जन्म स्थान',
    placePlaceholder: 'शहर का नाम लिखें…',
    placeHint: 'अंतर्निहित शहर एटलस (34,000+ स्थान) में खोजें।',
    advancedToggle: 'उन्नत: अक्षांश-देशांतर और समय क्षेत्र',
    latLabel: 'अक्षांश (Latitude)',
    lonLabel: 'देशांतर (Longitude)',
    tzLabel: 'समय क्षेत्र (Timezone)',
    tzPlaceholder: 'Asia/Kolkata या +05:30',
    advancedHint: 'अक्षांश और देशांतर भरने पर वे स्थान की खोज पर प्राथमिकता लेंगे। मैनुअल निर्देशांक के साथ समय क्षेत्र आवश्यक है।',
    ayanamsaLabel: 'अयनांश',
    nodesLabel: 'चंद्र पात (Rahu/Ketu)',
    nodesMean: 'मध्यम पात (Mean node)',
    nodesTrue: 'सत्य पात (True node)',
    submit: 'कुंडली बनाएँ',
    submitLoading: 'गणना हो रही है…',
    example: 'उदाहरण देखें',
    formNote: 'गणना सर्वर पर Swiss Ephemeris से होती है। कोई डेटा संग्रहीत नहीं किया जाता।',
    loading: 'आपकी कुंडली की गणना हो रही है…',
    welcomeTitle: 'आपकी वैदिक कुंडली, एक ही स्थान पर',
    welcomeText: 'जन्म विवरण दर्ज करें और ग्रह स्थिति, उत्तर व दक्षिण भारतीय कुंडली, नवांश, विंशोत्तरी दशा तथा पंचांग सहित पूरी कुंडली प्राप्त करें।',
    feature1: 'राशि व नवांश कुंडली (उत्तर और दक्षिण भारतीय शैली)',
    feature2: 'ग्रहों की स्थिति, नक्षत्र और अवस्थाएँ',
    feature3: 'भाव, राशियाँ और उनके स्वामी',
    feature4: 'विंशोत्तरी महादशा और अंतर्दशा समयरेखा',
    feature5: 'जन्म-दिन का पंचांग: तिथि, नक्षत्र, योग, करण और समय',
    summaryTitle: 'कुंडली सारांश',
    chartsTitle: 'कुंडलियाँ',
    chartsSubtitle: 'राशि (D-1) और नवांश (D-9) — शैली बदलें।',
    chartStyle: 'कुंडली शैली',
    north: 'उत्तर भारतीय',
    south: 'दक्षिण भारतीय',
    rasiTitle: 'राशि कुंडली (D-1)',
    navamsaTitle: 'नवांश कुंडली (D-9)',
    planetsTitle: 'ग्रह स्थितियाँ',
    colPlanet: 'ग्रह',
    colSign: 'राशि',
    colDegree: 'अंश',
    colHouse: 'भाव',
    colNakshatra: 'नक्षत्र',
    colDignity: 'अवस्था',
    housesTitle: 'भाव और राशियाँ',
    dashaTitle: 'विंशोत्तरी दशा',
    dashaSubtitle: 'चंद्र के नक्षत्र से आरंभ 120 वर्षों का चक्र।',
    panchangaTitle: 'पंचांग (जन्म दिन)',
    metaLabel: 'गणना विवरण',
    footerNote: 'OpenJyotish वेब संस्करण · गणना अपस्ट्रीम jhora इंजन द्वारा · GPL-3.0 लाइसेंस',

    errorRequired: 'कृपया जन्म तिथि, समय और स्थान भरें।',
    errorDate: 'कृपया 1800–2399 के बीच की मान्य जन्म तिथि चुनें।',
    errorTime: 'कृपया मान्य जन्म समय दर्ज करें।',
    errorLatLon: 'अक्षांश और देशांतर दोनों भरें, या स्थान का नाम दें।',
    errorTzRequired: 'मैनुअल निर्देशांक के लिए समय क्षेत्र आवश्यक है।',
    errorCoordRange: 'अक्षांश −90 से 90 और देशांतर −180 से 180 के बीच होना चाहिए।',
    errorPlaceNotFound: 'शहर एटलस में यह स्थान नहीं मिला। दूसरा शहर आज़माएँ या उन्नत विकल्प में अक्षांश, देशांतर और समय क्षेत्र भरें।',
    errorInvalidTz: 'मान्य IANA समय क्षेत्र (जैसे Asia/Kolkata) या UTC ऑफ़सेट (जैसे +05:30) दर्ज करें।',
    errorNetwork: 'सर्वर से संपर्क नहीं हो सका। कनेक्शन जाँचकर फिर प्रयास करें।',
    errorGeneric: 'कुंडली की गणना नहीं हो सकी। कृपया विवरण जाँचें और फिर प्रयास करें।',
    chartReady: '{place} के लिए कुंडली तैयार है।',

    suggestionEmpty: 'कोई मिलता-जुलता स्थान नहीं मिला',
    summaryLagnaLabel: 'लग्न',
    summaryMoonLabel: 'चंद्र',
    summarySunLabel: 'सूर्य',
    summaryDashaLabel: 'वर्तमान दशा',
    summaryNoDasha: 'उपलब्ध नहीं',
    summaryNakshatraPada: '{nakshatra} · चरण {pada}',
    padaShort: 'चरण {pada}',
    retroTitle: 'वक्री',
    summaryLord: 'स्वामी {lord}',
    summaryDashaAsOf: '{date} तक सक्रिय',
    summaryDashaUntil: '{date} तक',

    chartAriaRasi: 'राशि कुंडली (D-1)',
    chartAriaNavamsa: 'नवांश कुंडली (D-9)',
    chartLegend: 'संख्या 1–12 राशियाँ हैं (1 = मेष … 12 = मीन); La = लग्न। ग्रह संकेत: Su, Mo, Ma, Me, Ju, Ve, Sa, Ra, Ke। पूर्ण अंश नीचे तालिका में हैं।',
    centerRasi: 'राशि',
    centerNavamsa: 'नवांश',
    southSubRasi: 'दक्षिण भारतीय · D-1',
    southSubNavamsa: 'दक्षिण भारतीय · D-9',

    dashaCurrent: 'वर्तमान काल',
    dashaMahadasha: 'महादशा',
    dashaAntardasha: 'अंतर्दशा',
    dashaAsOf: '{date} तक',
    dashaUntil: '{date} तक',
    colPeriod: 'काल',
    colStart: 'आरंभ',
    colEnd: 'समाप्ति',
    colYears: 'वर्ष',
    yearsShort: '{n} वर्ष',
    badgeCurrent: 'वर्तमान',
    houseLabel: 'भाव {n}',
    houseLord: 'स्वामी {lord}',
    lagnaBadge: 'लग्न',

    panchangaTithi: 'तिथि',
    panchangaPaksha: 'पक्ष',
    panchangaNakshatra: 'नक्षत्र',
    panchangaYoga: 'योग',
    panchangaKarana: 'करण',
    panchangaMoonSign: 'चंद्र राशि',
    panchangaSunrise: 'सूर्योदय',
    panchangaSunset: 'सूर्यास्त',
    panchangaRahuKalam: 'राहु काल',
    panchangaGulikaKalam: 'गुलिक काल',
    panchangaYamaGandam: 'यम गंड',
    panchangaVarjya: 'वर्ज्य',
    panchangaDurmuhurta: 'दुर्मुहूर्त',
    panchangaUnavailable: 'इस जन्म तिथि के लिए पंचांग की गणना उपलब्ध नहीं है।',

    metaName: 'नाम',
    metaAyanamsa: 'अयनांश',
    metaAyanamsaValue: 'मान {v}°',
    metaNodes: 'पात',
    metaNodeMean: 'मध्यम',
    metaNodeTrue: 'सत्य',
    metaHouseSystem: 'भाव पद्धति',
    metaJulianDay: 'जूलियन दिवस',
    metaTimezone: 'समय क्षेत्र',
    metaEphemeris: 'इफेमेरिस',
    metaSwiss: 'Swiss Ephemeris फ़ाइलें',
    metaMoshier: 'Moshier विकल्प (Swiss फ़ाइलें नहीं)',
    metaCoordinates: '{lat}°, {lon}°',

    appTitleChat: 'OpenJyotish',
    appTaglineChat: 'वैदिक ज्योतिष सहायक',
    newChat: 'नई बातचीत',
    openHistory: 'बातचीत का इतिहास खोलें',
    closeHistory: 'इतिहास बंद करें',
    birthDetails: 'जन्म विवरण',
    conversations: 'बातचीत',
    historyLabel: 'सहेजी गई बातचीत',
    noConversations: 'अभी कोई बातचीत सहेजी नहीं गई है।',
    clearAll: 'सभी बातचीत मिटाएँ',
    clearAllConfirm: 'सभी सहेजी गई बातचीत मिटाएँ? इसे वापस नहीं लाया जा सकता।',
    clearAllDone: 'सभी सहेजी गई बातचीत मिटा दी गईं।',
    deleteConversation: 'बातचीत मिटाएँ',
    deleteConfirm: 'यह बातचीत मिटाएँ?',
    renameConversation: 'बातचीत का नाम बदलें',
    renamePrompt: 'बातचीत का नया नाम',
    chatWelcomeTitle: 'अपना वैदिक ज्योतिष प्रश्न पूछें',
    chatWelcomeText: 'बातचीत में जन्म विवरण लिखें (जैसे 1970-04-04 23:18 Chennai) या सटीक गणना के लिए जन्म विवरण खोलें।',
    chatPlaceholder: 'OpenJyotish को संदेश लिखें…',
    chatInputLabel: 'संदेश',
    chatSend: 'भेजें',
    chatSending: 'भेजा जा रहा है…',
    chatStop: 'रोकें',
    chatHint: 'भेजने के लिए Enter · नई पंक्ति के लिए Shift+Enter',
    chatThinking: 'गणना हो रही है…',
    chatErrorEmpty: 'पहले कोई संदेश लिखें।',
    chatErrorTooLong: 'संदेश बहुत लंबा है (अधिकतम 4000 अक्षर)।',
    chatErrorNetwork: 'सर्वर से संपर्क नहीं हो सका। कनेक्शन जाँचकर फिर प्रयास करें।',
    chatErrorGeneric: 'कुछ गलत हो गया। कृपया फिर प्रयास करें।',
    chatStopped: 'उत्तर रोक दिया गया।',
    chatCopy: 'कॉपी करें',
    chatCopied: 'कॉपी हो गया',
    chatRegenerate: 'फिर से बनाएँ',
    chatYou: 'आप',
    chatAssistant: 'OpenJyotish',
    chatRuleBased: 'नियम-आधारित सहायक · jhora इंजन',
    chatSuggestion1: 'मेरी कुंडली बनाओ',
    chatSuggestion2: 'चंद्र राशि',
    chatSuggestion3: 'विंशोत्तरी दशा',
    chatSuggestion4: 'पंचांग',
    chatSuggestionCompare: 'दो कुंडलियों की तुलना',
    birthTitle: 'जन्म विवरण',
    birthHint: 'कुंडली गणना के लिए उपयोग होता है। नीचे अनुमति दिए बिना कुछ भी सहेजा नहीं जाता।',
    birthName: 'नाम (वैकल्पिक)',
    birthDate: 'जन्म तिथि',
    birthTime: 'जन्म समय (24-घंटे)',
    birthPlace: 'जन्म स्थान',
    birthLat: 'अक्षांश (वैकल्पिक)',
    birthLon: 'देशांतर (वैकल्पिक)',
    birthTz: 'समय क्षेत्र (निर्देशांक के साथ)',
    birthRemember: 'इस बातचीत के लिए जन्म विवरण याद रखें',
    birthRememberHint: 'अनुमति वैकल्पिक है। आप कभी भी इस विंडो से सहेजा जन्म विवरण भुला सकते हैं।',
    birthSave: 'यह विवरण उपयोग करें',
    birthCancel: 'रद्द करें',
    birthClear: 'सहेजा विवरण भूलें',
    birthSaved: 'जन्म विवरण इस बातचीत से जुड़ गया।',
    birthForgotten: 'सहेजा जन्म विवरण हटा दिया गया।',
    birthRequired: 'जन्म तिथि, समय और स्थान (या समय क्षेत्र सहित निर्देशांक) दर्ज करें।',
    chartCardTitle: 'गणना की गई कुंडली',
    chartLagna: 'लग्न',
    chartMoon: 'चंद्र',
    chartSun: 'सूर्य',
    chartDasha: 'वर्तमान दशा',
    chartNavamsa: 'नवांश लग्न',
    chartPanchang: 'पंचांग',
    chartTithi: 'तिथि',
    chartNakshatra: 'नक्षत्र',
    chartOpenDetails: 'ग्रह स्थितियाँ देखें',
    chatExplanation: 'इस गणना के बारे में',
    chatCopyFailed: 'कॉपी नहीं हो सका',
    chatHistoryLoaded: 'बातचीत लोड हो गई।',
    chatUntitled: 'नई बातचीत'
  };

  var DICTS = { en: EN, hi: HI };

  var PLANET_HI = {
    sun: 'सूर्य', moon: 'चंद्र', mars: 'मंगल', mercury: 'बुध', jupiter: 'गुरु',
    venus: 'शुक्र', saturn: 'शनि', rahu: 'राहु', ketu: 'केतु'
  };

  var SIGN_HI = {
    Aries: 'मेष', Taurus: 'वृषभ', Gemini: 'मिथुन', Cancer: 'कर्क',
    Leo: 'सिंह', Virgo: 'कन्या', Libra: 'तुला', Scorpio: 'वृश्चिक',
    Sagittarius: 'धनु', Capricorn: 'मकर', Aquarius: 'कुम्भ', Pisces: 'मीन'
  };

  var DIGNITY_HI = {
    own: 'स्वगृही', exalted: 'उच्च', debilitated: 'नीच', moolatrikona: 'मूलत्रिकोण',
    friend: 'मित्र', enemy: 'शत्रु', neutral: 'सम', node: 'पात', lagna: 'लग्न'
  };

  var WEEKDAY_HI = {
    Sunday: 'रविवार', Monday: 'सोमवार', Tuesday: 'मंगलवार', Wednesday: 'बुधवार',
    Thursday: 'गुरुवार', Friday: 'शुक्रवार', Saturday: 'शनिवार'
  };

  var NAKSHATRA_HI = {
    Asvini: 'अश्विनी', Bharani: 'भरणी', Krittika: 'कृत्तिका', Rohini: 'रोहिणी',
    Mrigashira: 'मृगशिरा', Ardra: 'आर्द्रा', Punarvasu: 'पुनर्वसु', Pushya: 'पुष्य',
    Ashlesha: 'आश्लेषा', Magha: 'मघा', 'Purva Phalguni': 'पूर्वा फाल्गुनी',
    'Uttara Phalguni': 'उत्तरा फाल्गुनी', Hasta: 'हस्त', Chitra: 'चित्रा',
    Swati: 'स्वाति', Vishakha: 'विशाखा', Anuradha: 'अनुराधा', Jyeshtha: 'ज्येष्ठा',
    Mula: 'मूल', 'Purva Shadha': 'पूर्वाषाढ़ा', 'Uttara Shadha': 'उत्तराषाढ़ा',
    Shravana: 'श्रवण', Dhanishta: 'धनिष्ठा', Shatabhisha: 'शतभिषा',
    'Purva Bhadrapada': 'पूर्वा भाद्रपद', 'Uttara Bhadrapada': 'उत्तरा भाद्रपद',
    Revati: 'रेवती'
  };

  var TITHI_HI = {
    Pratipada: 'प्रतिपदा', Dwitiya: 'द्वितीया', Tritiya: 'तृतीया', Chaturthi: 'चतुर्थी',
    Panchami: 'पंचमी', Shashthi: 'षष्ठी', Saptami: 'सप्तमी', Ashtami: 'अष्टमी',
    Navami: 'नवमी', Dashami: 'दशमी', Ekadashi: 'एकादशी', Dwadashi: 'द्वादशी',
    Trayodashi: 'त्रयोदशी', Chaturdashi: 'चतुर्दशी', Purnima: 'पूर्णिमा', Amavasya: 'अमावस्या'
  };

  var PAKSHA_HI = { Shukla: 'शुक्ल पक्ष', Krishna: 'कृष्ण पक्ष' };

  function get(lang, key) {
    var dict = DICTS[lang] || EN;
    return Object.prototype.hasOwnProperty.call(dict, key) ? dict[key] : (EN[key] || key);
  }

  function format(lang, key, vars) {
    var text = get(lang, key);
    if (!vars) return text;
    return text.replace(/\{(\w+)\}/g, function (_, name) {
      return Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : '{' + name + '}';
    });
  }

  function keyOf(value) {
    return String(value == null ? '' : value).trim().toLowerCase();
  }

  function planetName(lang, value) {
    var key = keyOf(value);
    if (lang === 'hi' && PLANET_HI[key]) return PLANET_HI[key];
    return String(value == null ? '' : value);
  }

  function signName(lang, value) {
    if (lang === 'hi' && SIGN_HI[value]) return SIGN_HI[value];
    return String(value == null ? '' : value);
  }

  function dignityName(lang, value) {
    var key = keyOf(value);
    if (lang === 'hi' && DIGNITY_HI[key]) return DIGNITY_HI[key];
    return key ? key.charAt(0).toUpperCase() + key.slice(1) : '—';
  }

  function weekdayName(lang, value) {
    if (lang === 'hi' && WEEKDAY_HI[value]) return WEEKDAY_HI[value];
    return String(value == null ? '' : value);
  }

  function nakshatraName(lang, value) {
    if (lang === 'hi' && NAKSHATRA_HI[value]) return NAKSHATRA_HI[value];
    return String(value == null ? '' : value);
  }

  function tithiName(lang, value) {
    if (lang === 'hi' && TITHI_HI[value]) return TITHI_HI[value];
    return String(value == null ? '' : value);
  }

  function pakshaName(lang, value) {
    if (lang === 'hi' && PAKSHA_HI[value]) return PAKSHA_HI[value];
    return String(value == null ? '' : value);
  }

  return {
    dictionaries: DICTS,
    get: get,
    format: format,
    planetName: planetName,
    signName: signName,
    dignityName: dignityName,
    weekdayName: weekdayName,
    nakshatraName: nakshatraName,
    tithiName: tithiName,
    pakshaName: pakshaName
  };
});
