"use client";

// Owner interface in Hindi and Punjabi. Navigation and the Home page are translated; other pages fall back to English.
const T = {
  hi: {
    Home: "होम", "Ask Alaap": "आलाप से पूछें", Customers: "ग्राहक", Appointments: "अपॉइंटमेंट", Orders: "ऑर्डर",
    Leads: "लीड्स", Callbacks: "कॉलबैक", Conversations: "बातचीत", "Questions & reviews": "सवाल और रिव्यू",
    Offers: "ऑफ़र", Soundbox: "साउंडबॉक्स", "Your assistant": "आपकी असिस्टेंट", Setup: "सेटअप", "Share kit": "शेयर किट", Settings: "सेटिंग्स",
    "Messages sent": "भेजे गए मैसेज", "Plan & billing": "प्लान और बिलिंग", "Sign out": "साइन आउट", More: "और",
    Bookings: "बुकिंग", Chats: "चैट", Ask: "पूछें", "Good morning": "सुप्रभात", "Good afternoon": "नमस्ते",
    "Good evening": "शुभ संध्या", "Here's what your assistant did for": "देखिए आपकी असिस्टेंट ने इनके लिए क्या किया:",
    Today: "आज", "7 days": "7 दिन", "30 days": "30 दिन", "Booked by Alaap": "आलाप से बुकिंग",
    "Business brought in": "लाया गया कारोबार", "Customers answered": "ग्राहकों को जवाब", "Waiting for you": "आपका इंतज़ार",
    "Coming up": "आगे क्या है", "Latest conversations": "ताज़ा बातचीत", "See all": "सब देखें", All: "सब",
    "Finish setting up": "सेटअप पूरा करें", Continue: "आगे बढ़ें", "How well it's working": "कितना अच्छा चल रहा है",
    "This month": "इस महीने", "Last month": "पिछला महीना", Shop: "दुकान",
  },
  pa: {
    Home: "ਹੋਮ", "Ask Alaap": "ਆਲਾਪ ਨੂੰ ਪੁੱਛੋ", Customers: "ਗਾਹਕ", Appointments: "ਅਪੌਇੰਟਮੈਂਟ", Orders: "ਆਰਡਰ",
    Leads: "ਲੀਡਜ਼", Callbacks: "ਕਾਲਬੈਕ", Conversations: "ਗੱਲਬਾਤ", "Questions & reviews": "ਸਵਾਲ ਤੇ ਰਿਵਿਊ",
    Offers: "ਆਫ਼ਰ", Soundbox: "ਸਾਊਂਡਬਾਕਸ", "Your assistant": "ਤੁਹਾਡੀ ਅਸਿਸਟੈਂਟ", Setup: "ਸੈੱਟਅੱਪ", "Share kit": "ਸ਼ੇਅਰ ਕਿੱਟ", Settings: "ਸੈਟਿੰਗਜ਼",
    "Messages sent": "ਭੇਜੇ ਮੈਸੇਜ", "Plan & billing": "ਪਲਾਨ ਤੇ ਬਿਲਿੰਗ", "Sign out": "ਸਾਈਨ ਆਊਟ", More: "ਹੋਰ",
    Bookings: "ਬੁਕਿੰਗ", Chats: "ਚੈਟ", Ask: "ਪੁੱਛੋ", "Good morning": "ਸ਼ੁਭ ਸਵੇਰ", "Good afternoon": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ",
    "Good evening": "ਸ਼ੁਭ ਸ਼ਾਮ", "Here's what your assistant did for": "ਵੇਖੋ ਤੁਹਾਡੀ ਅਸਿਸਟੈਂਟ ਨੇ ਇਹਨਾਂ ਲਈ ਕੀ ਕੀਤਾ:",
    Today: "ਅੱਜ", "7 days": "7 ਦਿਨ", "30 days": "30 ਦਿਨ", "Booked by Alaap": "ਆਲਾਪ ਰਾਹੀਂ ਬੁਕਿੰਗ",
    "Business brought in": "ਲਿਆਂਦਾ ਕਾਰੋਬਾਰ", "Customers answered": "ਗਾਹਕਾਂ ਨੂੰ ਜਵਾਬ", "Waiting for you": "ਤੁਹਾਡੀ ਉਡੀਕ",
    "Coming up": "ਅੱਗੇ ਕੀ ਹੈ", "Latest conversations": "ਤਾਜ਼ਾ ਗੱਲਬਾਤ", "See all": "ਸਾਰੇ ਵੇਖੋ", All: "ਸਾਰੇ",
    "Finish setting up": "ਸੈੱਟਅੱਪ ਪੂਰਾ ਕਰੋ", Continue: "ਅੱਗੇ ਵਧੋ", "How well it's working": "ਕਿੰਨਾ ਵਧੀਆ ਚੱਲ ਰਿਹਾ ਹੈ",
    "This month": "ਇਸ ਮਹੀਨੇ", "Last month": "ਪਿਛਲਾ ਮਹੀਨਾ", Shop: "ਦੁਕਾਨ",
  },
};
export const LANGS = [["en", "EN"], ["hi", "हिं"], ["pa", "ਪੰ"]];

export function getLang() {
  try { return localStorage.getItem("alaap_lang") || "en"; } catch { return "en"; }
}
export function setLang(l) {
  try { localStorage.setItem("alaap_lang", l); } catch {}
}
export function translate(lang, text) {
  return (T[lang] && T[lang][text]) || text;
}
