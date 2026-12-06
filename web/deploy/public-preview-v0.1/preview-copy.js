/* Public Preview V0.1 notices. Presentation-only; app.js remains authoritative. */
(() => {
  const copy = {
    en: {
      preview: 'PUBLIC PREVIEW V0.1',
      underdev: 'Research features are under development. No participant data collection or submission is enabled.',
      scrollExperimental: 'EXPERIMENTAL',
    },
    ar: {
      preview: 'معاينة عامة V0.1',
      underdev: 'ميزات البحث قيد التطوير. لا يتم جمع بيانات المشاركين أو إرسالها.',
      scrollExperimental: 'تجريبي',
    },
  };
  const apply = () => {
    const lang = document.documentElement.lang === 'ar' ? 'ar' : 'en';
    document.querySelectorAll('[data-preview-copy]').forEach((element) => {
      element.textContent = copy[lang][element.dataset.previewCopy];
    });
  };
  apply();
  new MutationObserver(apply).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
})();
