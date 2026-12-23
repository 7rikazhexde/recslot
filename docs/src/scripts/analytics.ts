// Google Analytics 4 for this site, loaded only after the reader agrees.
// Before that, and after a refusal, nothing is requested from Google.
import * as CookieConsent from "vanilla-cookieconsent";
import type { Translation } from "vanilla-cookieconsent";

const MEASUREMENT_ID = "G-7BECE7R7QD"; // public: it is in every page's script
// Local previews and forks must not be counted.
const MEASURED_HOST = "7rikazhexde.github.io";
// The host is shared with other projects' sites, so the cookies stay in this one.
const COOKIE_PATH = import.meta.env.BASE_URL.replace(/\/*$/, "/");

const texts = {
  en: {
    title: "Help improve these docs?",
    description: `With your consent, Google Analytics counts which pages are read, using cookies. See <a href="${COOKIE_PATH}reference/privacy-policy/">Privacy Policy</a>.`,
    accept: "Accept",
    reject: "Reject",
  },
  ja: {
    title: "アクセス解析へのご協力のお願い",
    description: `同意いただいた場合だけ、Google アナリティクスが Cookie を使い、どのページが読まれたかを集計します。詳細は<a href="${COOKIE_PATH}ja/reference/privacy-policy/">プライバシーポリシー</a>を参照してください。`,
    accept: "同意する",
    reject: "拒否する",
  },
};

function translation({ title, description, accept, reject }: typeof texts.en): Translation {
  return {
    consentModal: {
      title,
      description,
      acceptAllBtn: accept,
      acceptNecessaryBtn: reject,
    },
    // Required by the library, but never opened: there is only one choice.
    preferencesModal: { sections: [] },
  };
}

function loadAnalytics(): void {
  if (location.hostname !== MEASURED_HOST || !CookieConsent.acceptedCategory("analytics")) return;
  const layer: unknown[] = ((window as { dataLayer?: unknown[] }).dataLayer ??= []);
  // gtag.js reads the `arguments` object itself; an array would be ignored.
  function gtag(..._args: unknown[]): void {
    layer.push(arguments);
  }
  gtag("consent", "default", {
    analytics_storage: "granted",
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
  });
  gtag("js", new Date());
  gtag("config", MEASUREMENT_ID, {
    cookie_path: COOKIE_PATH,
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
  });
  const script = document.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${MEASUREMENT_ID}`;
  document.head.append(script);
}

void CookieConsent.run({
  cookie: { name: "recslot_consent", path: COOKIE_PATH },
  guiOptions: {
    consentModal: { layout: "box", position: "bottom right", equalWeightButtons: true },
  },
  categories: {
    analytics: {
      // Withdrawing the consent removes the cookies; the reload ends the loaded script.
      autoClear: { cookies: [{ name: /^_ga/, path: COOKIE_PATH }], reloadPage: true },
    },
  },
  onConsent: loadAnalytics,
  onChange: () => {
    // Google's opt-out switch. Without it, the loaded script writes its cookie again when the
    // page is left for the reload above.
    (window as unknown as Record<string, boolean>)[`ga-disable-${MEASUREMENT_ID}`] =
      !CookieConsent.acceptedCategory("analytics");
    loadAnalytics();
  },
  language: {
    default: "en",
    autoDetect: "document",
    translations: { en: translation(texts.en), ja: translation(texts.ja) },
  },
});

for (const button of document.querySelectorAll("[data-cookie-settings]")) {
  button.addEventListener("click", () => CookieConsent.show(true));
}
