(() => {
  'use strict';

  if (window.__phantomA11yLoaded) return;
  window.__phantomA11yLoaded = true;

  const STORAGE_KEY = 'phantom_a11y_settings';
  const DEFAULTS = Object.freeze({
    textScale: 100,
    darkMode: false,
    highContrast: false,
    pauseMotion: false
  });
  const MIN_SCALE = 90;
  const MAX_SCALE = 140;
  const SCALE_STEP = 10;

  function sanitizeState(raw) {
    if (!raw || typeof raw !== 'object') return { ...DEFAULTS };
    const parsedScale = Number(raw.textScale);
    const textScale = Number.isFinite(parsedScale)
      ? Math.min(MAX_SCALE, Math.max(MIN_SCALE, Math.round(parsedScale / SCALE_STEP) * SCALE_STEP))
      : DEFAULTS.textScale;
    return {
      textScale,
      darkMode: Boolean(raw.darkMode),
      highContrast: Boolean(raw.highContrast),
      pauseMotion: Boolean(raw.pauseMotion)
    };
  }

  function loadSettings() {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      return saved ? sanitizeState(JSON.parse(saved)) : { ...DEFAULTS };
    } catch {
      return { ...DEFAULTS };
    }
  }

  function saveSettings(next) {
    try {
      const isDefault =
        next.textScale === DEFAULTS.textScale &&
        !next.darkMode &&
        !next.highContrast &&
        !next.pauseMotion;
      if (isDefault) {
        window.localStorage.removeItem(STORAGE_KEY);
      } else {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      }
    } catch {
      // Ignore storage errors in restricted browsing modes.
    }
  }

  let state = loadSettings();

  const DOC_CSS = `
    html[data-a11y-zoom="active"] body {
      zoom: var(--phantom-a11y-zoom, 1);
    }

    html[data-a11y-pause="true"],
    html[data-a11y-pause="true"] *,
    html[data-a11y-pause="true"] *::before,
    html[data-a11y-pause="true"] *::after {
      animation-duration: 0.001ms !important;
      animation-iteration-count: 1 !important;
      animation-play-state: paused !important;
      transition-duration: 0.001ms !important;
      transition-delay: 0ms !important;
      scroll-behavior: auto !important;
    }

    html[data-a11y-pause="true"] *:hover {
      transform: none !important;
    }

    /* Dark Mode (UTampa Charcoal & Crimson) */
    html[data-a11y-dark="true"] {
      color-scheme: dark;
      --bg: #14191b;
      --paper: #14191b;
      --panel: #1d2427;
      --line: #354147;
      --text: #f3f5f6;
      --ink: #f3f5f6;
      --muted: #b4c0c7;
      --red: #d9384e;
    }

    html[data-a11y-dark="true"] body,
    html[data-a11y-dark="true"] body.staff-page,
    html[data-a11y-dark="true"] body.support-page {
      background: #14191b !important;
      color: #f3f5f6 !important;
    }

    html[data-a11y-dark="true"] .site-header {
      background: #1a2124 !important;
      color: #f3f5f6 !important;
      border-bottom: 1px solid #354147;
    }

    html[data-a11y-dark="true"] .topbar,
    html[data-a11y-dark="true"] header:not(.site-header) {
      background: #1a2124 !important;
      color: #f3f5f6 !important;
      border-top-color: #d9384e !important;
      border-bottom: 1px solid #354147 !important;
    }

    html[data-a11y-dark="true"] .panel,
    html[data-a11y-dark="true"] .card,
    html[data-a11y-dark="true"] .inbox,
    html[data-a11y-dark="true"] .dropdown,
    html[data-a11y-dark="true"] .help-section aside,
    html[data-a11y-dark="true"] .pathway-card:not(.featured),
    html[data-a11y-dark="true"] .action-card,
    html[data-a11y-dark="true"] .application-inbox,
    html[data-a11y-dark="true"] .exploreSubmitBtn,
    html[data-a11y-dark="true"] .syllabusReviewBtn,
    html[data-a11y-dark="true"] .compose-popup,
    html[data-a11y-dark="true"] .teacher-compose,
    html[data-a11y-dark="true"] .syllabus-box,
    html[data-a11y-dark="true"] .syllabus-card,
    html[data-a11y-dark="true"] .review-intro,
    html[data-a11y-dark="true"] main > p[style],
    html[data-a11y-dark="true"] body.support-page main {
      background: #1d2427 !important;
      color: #f3f5f6 !important;
      border-color: #354147 !important;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4) !important;
    }

    html[data-a11y-dark="true"] .mail-row,
    html[data-a11y-dark="true"] .application-row,
    html[data-a11y-dark="true"] .student-note,
    html[data-a11y-dark="true"] .request-item,
    html[data-a11y-dark="true"] .inbox-header,
    html[data-a11y-dark="true"] .inbox-tabs,
    html[data-a11y-dark="true"] .mail-tabs,
    html[data-a11y-dark="true"] .card-header,
    html[data-a11y-dark="true"] .result-heading,
    html[data-a11y-dark="true"] .evidence-row,
    html[data-a11y-dark="true"] .summary,
    html[data-a11y-dark="true"] .divider,
    html[data-a11y-dark="true"] .course-file {
      border-color: #354147 !important;
    }

    html[data-a11y-dark="true"] .mail-tabs a[aria-current="page"] {
      background: #c8283e !important;
      color: #ffffff !important;
      border-color: #c8283e !important;
    }

    html[data-a11y-dark="true"] .pathway-card.featured {
      background: #b82035 !important;
      color: #ffffff !important;
      border-color: #d9384e !important;
    }

    html[data-a11y-dark="true"] .guidance-band {
      background: #1a2124 !important;
      color: #f3f5f6 !important;
    }

    html[data-a11y-dark="true"] .guidance-steps article {
      border-bottom-color: #354147 !important;
    }

    html[data-a11y-dark="true"] .guidance-steps p,
    html[data-a11y-dark="true"] .section-heading > p,
    html[data-a11y-dark="true"] .pathway-card:not(.featured) p,
    html[data-a11y-dark="true"] .help-section > div > p:not(.overline),
    html[data-a11y-dark="true"] .help-section aside p,
    html[data-a11y-dark="true"] .muted,
    html[data-a11y-dark="true"] .back,
    html[data-a11y-dark="true"] .help,
    html[data-a11y-dark="true"] .note,
    html[data-a11y-dark="true"] .intro,
    html[data-a11y-dark="true"] .page-description,
    html[data-a11y-dark="true"] .section-label,
    html[data-a11y-dark="true"] .student-details dt,
    html[data-a11y-dark="true"] .summary dt,
    html[data-a11y-dark="true"] .evidence-row p,
    html[data-a11y-dark="true"] .action-card p,
    html[data-a11y-dark="true"] .exploreSubmitBtn p,
    html[data-a11y-dark="true"] .syllabusReviewBtn p,
    html[data-a11y-dark="true"] .inbox-empty p,
    html[data-a11y-dark="true"] .inbox-note,
    html[data-a11y-dark="true"] .application-row-bottom,
    html[data-a11y-dark="true"] .teacher-signature p,
    html[data-a11y-dark="true"] .comments-section p,
    html[data-a11y-dark="true"] .match-score p,
    html[data-a11y-dark="true"] .course-match p,
    html[data-a11y-dark="true"] .file-note,
    html[data-a11y-dark="true"] .file-actions span,
    html[data-a11y-dark="true"] .student-note small,
    html[data-a11y-dark="true"] #messageStatus,
    html[data-a11y-dark="true"] .compose-status,
    html[data-a11y-dark="true"] .staff-page p,
    html[data-a11y-dark="true"] .staff-page small,
    html[data-a11y-dark="true"] footer {
      color: #b4c0c7 !important;
    }

    html[data-a11y-dark="true"] .light-button {
      background: #252e32 !important;
      color: #f3f5f6 !important;
      border: 1px solid #4c5c64 !important;
    }

    html[data-a11y-dark="true"] .red-button,
    html[data-a11y-dark="true"] .site-header .nav-staff,
    html[data-a11y-dark="true"] button.primary,
    html[data-a11y-dark="true"] .runMatchBtn,
    html[data-a11y-dark="true"] .accept-button,
    html[data-a11y-dark="true"] .contact-student,
    html[data-a11y-dark="true"] .contactTeacherBtn,
    html[data-a11y-dark="true"] .inbox-tab.active,
    html[data-a11y-dark="true"] .request-actions a,
    html[data-a11y-dark="true"] .request-actions button,
    html[data-a11y-dark="true"] .staff-page button,
    html[data-a11y-dark="true"] .mail-heading button,
    html[data-a11y-dark="true"] form.panel button[type="submit"] {
      background: #c8283e !important;
      color: #ffffff !important;
      border-color: #c8283e !important;
    }

    html[data-a11y-dark="true"] .decline-button,
    html[data-a11y-dark="true"] .inbox-tab:not(.active),
    html[data-a11y-dark="true"] #clearTeacherSignature {
      background: #252e32 !important;
      color: #f3f5f6 !important;
      border-color: #4c5c64 !important;
    }

    html[data-a11y-dark="true"] input:not([type="checkbox"]):not([type="radio"]):not([type="file"]),
    html[data-a11y-dark="true"] select,
    html[data-a11y-dark="true"] textarea {
      background: #121719 !important;
      color: #f3f5f6 !important;
      border-color: #425057 !important;
    }

    html[data-a11y-dark="true"] input[readonly] {
      background: #1b2225 !important;
      color: #b4c0c7 !important;
    }

    html[data-a11y-dark="true"] input::placeholder,
    html[data-a11y-dark="true"] textarea::placeholder {
      color: #8f9ea6 !important;
    }

    html[data-a11y-dark="true"] .upload {
      background: #231b1e !important;
      border-color: #9e4756 !important;
    }

    html[data-a11y-dark="true"] input::file-selector-button {
      background: #252e32 !important;
      color: #ff8f9b !important;
      border-color: #6b3943 !important;
    }

    html[data-a11y-dark="true"] .connection-note,
    html[data-a11y-dark="true"] .badge,
    html[data-a11y-dark="true"] .count-badge,
    html[data-a11y-dark="true"] .result-symbol,
    html[data-a11y-dark="true"] .icon,
    html[data-a11y-dark="true"] .notice,
    html[data-a11y-dark="true"] .approval-label,
    html[data-a11y-dark="true"] .review-label {
      background: #252e32 !important;
      color: #f3f5f6 !important;
      border-color: #354147 !important;
    }

    html[data-a11y-dark="true"] .result-symbol,
    html[data-a11y-dark="true"] .icon,
    html[data-a11y-dark="true"] .count-badge {
      color: #ff8f9b !important;
    }

    html[data-a11y-dark="true"] .dropdown a:hover,
    html[data-a11y-dark="true"] .dropdown a:focus-visible,
    html[data-a11y-dark="true"] .dropdown a[aria-current="page"],
    html[data-a11y-dark="true"] .action-card:hover,
    html[data-a11y-dark="true"] .application-row:hover,
    html[data-a11y-dark="true"] .mail-row:hover,
    html[data-a11y-dark="true"] .exploreSubmitBtn:hover,
    html[data-a11y-dark="true"] .syllabusReviewBtn:hover,
    html[data-a11y-dark="true"] .inbox-tab:not(.active):hover {
      background: #2b2024 !important;
      color: #ff9aa6 !important;
    }

    html[data-a11y-dark="true"] body.support-page a,
    html[data-a11y-dark="true"] body.staff-page main > a,
    html[data-a11y-dark="true"] .back-link,
    html[data-a11y-dark="true"] .help-section aside a,
    html[data-a11y-dark="true"] .file-actions a,
    html[data-a11y-dark="true"] .open-request,
    html[data-a11y-dark="true"] .inbox-note a,
    html[data-a11y-dark="true"] .error,
    html[data-a11y-dark="true"] #status {
      color: #ff8f9b !important;
    }

    html[data-a11y-dark="true"] .status-pending,
    html[data-a11y-dark="true"] .request-pending,
    html[data-a11y-dark="true"] .match-yellow {
      background: #3a3014 !important;
      color: #ffe28a !important;
      border-color: #6b581e !important;
    }

    html[data-a11y-dark="true"] .status-accepted,
    html[data-a11y-dark="true"] .request-accepted,
    html[data-a11y-dark="true"] .match-green {
      background: #143321 !important;
      color: #8ee0ad !important;
      border-color: #275c3c !important;
    }

    html[data-a11y-dark="true"] .status-declined,
    html[data-a11y-dark="true"] .request-declined,
    html[data-a11y-dark="true"] .match-red {
      background: #3b1920 !important;
      color: #ff9aa6 !important;
      border-color: #6e2a37 !important;
    }

    html[data-a11y-dark="true"] .site-footer {
      background: #0e1214 !important;
      border-top: 1px solid #354147;
    }

    html[data-a11y-dark="true"] .skip-link {
      background: #1d2427 !important;
      color: #f3f5f6 !important;
    }

    html[data-a11y-dark="true"] #teacherSignatureCanvas,
    html[data-a11y-dark="true"] #student-signature,
    html[data-a11y-dark="true"] #review-signature {
      background: #ffffff !important;
    }

    /* High Contrast (WCAG AAA style) */
    html[data-a11y-contrast="true"] {
      color-scheme: dark;
      --bg: #000000;
      --paper: #000000;
      --panel: #000000;
      --line: #ffffff;
      --text: #ffffff;
      --ink: #ffffff;
      --muted: #ffffff;
      --red: #ff3b52;
    }

    html[data-a11y-contrast="true"] body,
    html[data-a11y-contrast="true"] body.staff-page,
    html[data-a11y-contrast="true"] body.support-page {
      background: #000000 !important;
      color: #ffffff !important;
    }

    html[data-a11y-contrast="true"] .site-header,
    html[data-a11y-contrast="true"] .topbar,
    html[data-a11y-contrast="true"] header:not(.site-header),
    html[data-a11y-contrast="true"] .guidance-band,
    html[data-a11y-contrast="true"] .site-footer {
      background: #000000 !important;
      color: #ffffff !important;
      border-color: #ffffff !important;
      border-bottom: 2px solid #ffffff !important;
    }

    html[data-a11y-contrast="true"] .hero-shade {
      background: rgba(0, 0, 0, 0.85) !important;
    }

    html[data-a11y-contrast="true"] .panel,
    html[data-a11y-contrast="true"] .card,
    html[data-a11y-contrast="true"] .inbox,
    html[data-a11y-contrast="true"] .dropdown,
    html[data-a11y-contrast="true"] .help-section aside,
    html[data-a11y-contrast="true"] .pathway-card,
    html[data-a11y-contrast="true"] .action-card,
    html[data-a11y-contrast="true"] .application-inbox,
    html[data-a11y-contrast="true"] .exploreSubmitBtn,
    html[data-a11y-contrast="true"] .syllabusReviewBtn,
    html[data-a11y-contrast="true"] .compose-popup,
    html[data-a11y-contrast="true"] .teacher-compose,
    html[data-a11y-contrast="true"] .syllabus-box,
    html[data-a11y-contrast="true"] .syllabus-card,
    html[data-a11y-contrast="true"] .review-intro,
    html[data-a11y-contrast="true"] .notice,
    html[data-a11y-contrast="true"] .connection-note,
    html[data-a11y-contrast="true"] main > p[style],
    html[data-a11y-contrast="true"] body.support-page main {
      background: #000000 !important;
      color: #ffffff !important;
      border: 2px solid #ffffff !important;
      box-shadow: none !important;
    }

    html[data-a11y-contrast="true"] .pathway-card.featured {
      background: #b82035 !important;
      color: #ffffff !important;
      border: 2px solid #ffffff !important;
    }

    html[data-a11y-contrast="true"] p,
    html[data-a11y-contrast="true"] dt,
    html[data-a11y-contrast="true"] dd,
    html[data-a11y-contrast="true"] small,
    html[data-a11y-contrast="true"] label,
    html[data-a11y-contrast="true"] .muted,
    html[data-a11y-contrast="true"] .help,
    html[data-a11y-contrast="true"] .note,
    html[data-a11y-contrast="true"] .section-label,
    html[data-a11y-contrast="true"] .page-description,
    html[data-a11y-contrast="true"] footer {
      color: #ffffff !important;
    }

    html[data-a11y-contrast="true"] a:not(.action-link):not(.pathway-card):not(.action-card):not(.exploreSubmitBtn):not(.syllabusReviewBtn):not(.nav-staff):not(.wordmark):not(.inbox-tab):not(.application-row):not(.mail-row):not(.contact-student):not(.contactTeacherBtn):not(.button) {
      color: #ffff00 !important;
      text-decoration: underline !important;
    }

    html[data-a11y-contrast="true"] .red-button,
    html[data-a11y-contrast="true"] .site-header .nav-staff,
    html[data-a11y-contrast="true"] button.primary,
    html[data-a11y-contrast="true"] .runMatchBtn,
    html[data-a11y-contrast="true"] .accept-button,
    html[data-a11y-contrast="true"] .contact-student,
    html[data-a11y-contrast="true"] .contactTeacherBtn,
    html[data-a11y-contrast="true"] .inbox-tab.active,
    html[data-a11y-contrast="true"] .request-actions a,
    html[data-a11y-contrast="true"] .request-actions button,
    html[data-a11y-contrast="true"] .staff-page button,
    html[data-a11y-contrast="true"] .mail-heading button,
    html[data-a11y-contrast="true"] form.panel button[type="submit"] {
      background: #b82035 !important;
      color: #ffffff !important;
      border: 2px solid #ffffff !important;
    }

    html[data-a11y-contrast="true"] .light-button,
    html[data-a11y-contrast="true"] .decline-button,
    html[data-a11y-contrast="true"] .inbox-tab:not(.active),
    html[data-a11y-contrast="true"] #clearTeacherSignature,
    html[data-a11y-contrast="true"] .menu-button,
    html[data-a11y-contrast="true"] button {
      background: #000000 !important;
      color: #ffffff !important;
      border: 2px solid #ffffff !important;
    }

    html[data-a11y-contrast="true"] input:not([type="checkbox"]):not([type="radio"]):not([type="file"]),
    html[data-a11y-contrast="true"] select,
    html[data-a11y-contrast="true"] textarea {
      background: #000000 !important;
      color: #ffffff !important;
      border: 2px solid #ffffff !important;
    }

    html[data-a11y-contrast="true"] input::file-selector-button {
      background: #000000 !important;
      color: #ffff00 !important;
      border: 2px solid #ffffff !important;
    }

    html[data-a11y-contrast="true"] .badge,
    html[data-a11y-contrast="true"] .count-badge,
    html[data-a11y-contrast="true"] .status-badge,
    html[data-a11y-contrast="true"] .request-badge,
    html[data-a11y-contrast="true"] .match-percent,
    html[data-a11y-contrast="true"] .approval-label,
    html[data-a11y-contrast="true"] .review-label,
    html[data-a11y-contrast="true"] .result-symbol,
    html[data-a11y-contrast="true"] .icon {
      background: #000000 !important;
      color: #ffff00 !important;
      border: 2px solid #ffffff !important;
    }

    html[data-a11y-contrast="true"] *:focus-visible {
      outline: 3px solid #ffd400 !important;
      outline-offset: 3px !important;
    }

    html[data-a11y-contrast="true"] #teacherSignatureCanvas,
    html[data-a11y-contrast="true"] #student-signature,
    html[data-a11y-contrast="true"] #review-signature {
      background: #ffffff !important;
      border: 2px solid #ffd400 !important;
    }
  `;

  const EXPLORER_SHADOW_CSS = `
    :host([data-a11y-zoom="active"]) .scroll {
      zoom: var(--phantom-a11y-zoom, 1);
    }

    :host([data-a11y-pause="true"]),
    :host([data-a11y-pause="true"]) *,
    :host([data-a11y-pause="true"]) *::before,
    :host([data-a11y-pause="true"]) *::after {
      animation-duration: 0.001ms !important;
      animation-iteration-count: 1 !important;
      animation-play-state: paused !important;
      transition-duration: 0.001ms !important;
      transition-delay: 0ms !important;
      scroll-behavior: auto !important;
    }

    :host([data-a11y-pause="true"]) *:hover {
      transform: none !important;
    }

    /* Dark Mode inside Explorer / Review Shadow DOM */
    :host([data-a11y-dark="true"]) {
      --ink: #f3f5f6;
      --paper: #14191b;
      --red: #d9384e;
      color: #f3f5f6;
      color-scheme: dark;
    }

    :host([data-a11y-dark="true"]) .scroll {
      background: #14191b !important;
      color: #f3f5f6 !important;
    }

    :host([data-a11y-dark="true"]) header:not(.site-header) {
      background: #1a2124 !important;
      border-top-color: #d9384e !important;
    }

    :host([data-a11y-dark="true"]) .workspace-nav {
      background: #1d2427 !important;
      border-bottom-color: #354147 !important;
    }

    :host([data-a11y-dark="true"]) .workspace-nav a,
    :host([data-a11y-dark="true"]) #transient-status a,
    :host([data-a11y-dark="true"]) .syllabus-actions a,
    :host([data-a11y-dark="true"]) .account-box a {
      color: #ff8f9b !important;
    }

    :host([data-a11y-dark="true"]) .panel,
    :host([data-a11y-dark="true"]) .card,
    :host([data-a11y-dark="true"]) .review-intro,
    :host([data-a11y-dark="true"]) .syllabus-card,
    :host([data-a11y-dark="true"]) .shopping-panel,
    :host([data-a11y-dark="true"]) .account-box,
    :host([data-a11y-dark="true"]) .settings {
      background: #1d2427 !important;
      color: #f3f5f6 !important;
      border-color: #354147 !important;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4) !important;
    }

    :host([data-a11y-dark="true"]) #student-answers > div,
    :host([data-a11y-dark="true"]) .shopping-panel li,
    :host([data-a11y-dark="true"]) th {
      background: #252e32 !important;
      color: #f3f5f6 !important;
    }

    :host([data-a11y-dark="true"]) #student-answers strong,
    :host([data-a11y-dark="true"]) .muted,
    :host([data-a11y-dark="true"]) .meta,
    :host([data-a11y-dark="true"]) .filter-help,
    :host([data-a11y-dark="true"]) .note,
    :host([data-a11y-dark="true"]) .status,
    :host([data-a11y-dark="true"]) .review-message,
    :host([data-a11y-dark="true"]) .syllabus-context,
    :host([data-a11y-dark="true"]) .syllabus-empty,
    :host([data-a11y-dark="true"]) .account-box p,
    :host([data-a11y-dark="true"]) .empty,
    :host([data-a11y-dark="true"]) th {
      color: #b4c0c7 !important;
    }

    :host([data-a11y-dark="true"]) .empty strong,
    :host([data-a11y-dark="true"]) .review-eyebrow {
      color: #ff8f9b !important;
    }

    :host([data-a11y-dark="true"]) .review-steps span,
    :host([data-a11y-dark="true"]) .badge {
      background: #2c1e22 !important;
      border-color: #6b3943 !important;
      color: #ffb3bc !important;
    }

    :host([data-a11y-dark="true"]) button,
    :host([data-a11y-dark="true"]) input:not([type="checkbox"]):not([type="radio"]):not([type="file"]),
    :host([data-a11y-dark="true"]) select,
    :host([data-a11y-dark="true"]) textarea,
    :host([data-a11y-dark="true"]) .account-ear > summary,
    :host([data-a11y-dark="true"]) .destination-icon,
    :host([data-a11y-dark="true"]) .review-page #view-original {
      background: #121719 !important;
      color: #f3f5f6 !important;
      border-color: #425057 !important;
    }

    :host([data-a11y-dark="true"]) button:hover:enabled {
      background: #2b2024 !important;
    }

    :host([data-a11y-dark="true"]) button.primary,
    :host([data-a11y-dark="true"]) button.primary:hover:enabled {
      background: #c8283e !important;
      color: #ffffff !important;
      border-color: #c8283e !important;
    }

    :host([data-a11y-dark="true"]) .app-tabs [role="tab"] {
      color: #b4c0c7 !important;
      background: none !important;
    }

    :host([data-a11y-dark="true"]) .app-tabs [aria-selected="true"] {
      color: #ff8f9b !important;
      border-bottom-color: #d9384e !important;
    }

    :host([data-a11y-dark="true"]) .school[aria-pressed="true"] {
      background: #2b2024 !important;
      border-color: #d9384e !important;
    }

    :host([data-a11y-dark="true"]) td,
    :host([data-a11y-dark="true"]) .destination,
    :host([data-a11y-dark="true"]) .app-tabs,
    :host([data-a11y-dark="true"]) .transient-course,
    :host([data-a11y-dark="true"]) .course + .course,
    :host([data-a11y-dark="true"]) .syllabus-actions,
    :host([data-a11y-dark="true"]) .topic-check,
    :host([data-a11y-dark="true"]) .debug-footer {
      border-color: #354147 !important;
    }

    :host([data-a11y-dark="true"]) .syllabus-render {
      background: #121719 !important;
    }

    :host([data-a11y-dark="true"]) #student-signature,
    :host([data-a11y-dark="true"]) #review-signature {
      background: #ffffff !important;
    }

    /* High Contrast inside Explorer / Review Shadow DOM */
    :host([data-a11y-contrast="true"]) {
      --ink: #ffffff;
      --paper: #000000;
      --red: #ff3b52;
      color: #ffffff;
      color-scheme: dark;
    }

    :host([data-a11y-contrast="true"]) .scroll,
    :host([data-a11y-contrast="true"]) header:not(.site-header),
    :host([data-a11y-contrast="true"]) .workspace-nav,
    :host([data-a11y-contrast="true"]) .panel,
    :host([data-a11y-contrast="true"]) .card,
    :host([data-a11y-contrast="true"]) .review-intro,
    :host([data-a11y-contrast="true"]) .syllabus-card,
    :host([data-a11y-contrast="true"]) .shopping-panel,
    :host([data-a11y-contrast="true"]) .shopping-panel li,
    :host([data-a11y-contrast="true"]) .account-box,
    :host([data-a11y-contrast="true"]) .settings,
    :host([data-a11y-contrast="true"]) #student-answers > div,
    :host([data-a11y-contrast="true"]) th {
      background: #000000 !important;
      color: #ffffff !important;
      border-color: #ffffff !important;
      box-shadow: none !important;
    }

    :host([data-a11y-contrast="true"]) .panel,
    :host([data-a11y-contrast="true"]) .card,
    :host([data-a11y-contrast="true"]) .shopping-panel,
    :host([data-a11y-contrast="true"]) .account-box,
    :host([data-a11y-contrast="true"]) .syllabus-card,
    :host([data-a11y-contrast="true"]) .transient-course {
      border: 2px solid #ffffff !important;
    }

    :host([data-a11y-contrast="true"]) .muted,
    :host([data-a11y-contrast="true"]) .meta,
    :host([data-a11y-contrast="true"]) .filter-help,
    :host([data-a11y-contrast="true"]) .note,
    :host([data-a11y-contrast="true"]) .status,
    :host([data-a11y-contrast="true"]) .review-message,
    :host([data-a11y-contrast="true"]) .syllabus-context,
    :host([data-a11y-contrast="true"]) .syllabus-empty,
    :host([data-a11y-contrast="true"]) .account-box p,
    :host([data-a11y-contrast="true"]) .empty,
    :host([data-a11y-contrast="true"]) .empty strong,
    :host([data-a11y-contrast="true"]) th,
    :host([data-a11y-contrast="true"]) td {
      color: #ffffff !important;
    }

    :host([data-a11y-contrast="true"]) a {
      color: #ffff00 !important;
      text-decoration: underline !important;
    }

    :host([data-a11y-contrast="true"]) button,
    :host([data-a11y-contrast="true"]) input:not([type="checkbox"]):not([type="radio"]):not([type="file"]),
    :host([data-a11y-contrast="true"]) select,
    :host([data-a11y-contrast="true"]) textarea,
    :host([data-a11y-contrast="true"]) .account-ear > summary,
    :host([data-a11y-contrast="true"]) .review-page #view-original {
      background: #000000 !important;
      color: #ffffff !important;
      border: 2px solid #ffffff !important;
    }

    :host([data-a11y-contrast="true"]) button.primary,
    :host([data-a11y-contrast="true"]) button.primary:hover:enabled {
      background: #b82035 !important;
      color: #ffffff !important;
      border: 2px solid #ffffff !important;
    }

    :host([data-a11y-contrast="true"]) button:hover:enabled {
      background: #222222 !important;
      color: #ffff00 !important;
    }

    :host([data-a11y-contrast="true"]) .app-tabs [role="tab"] {
      background: #000000 !important;
      color: #ffffff !important;
      border: 0 !important;
      border-bottom: 3px solid transparent !important;
    }

    :host([data-a11y-contrast="true"]) .app-tabs [aria-selected="true"] {
      color: #ffff00 !important;
      border-bottom-color: #ffff00 !important;
    }

    :host([data-a11y-contrast="true"]) .school[aria-pressed="true"] {
      background: #000000 !important;
      border: 2px solid #ffd400 !important;
    }

    :host([data-a11y-contrast="true"]) *:focus-visible {
      outline: 3px solid #ffd400 !important;
      outline-offset: 3px !important;
    }

    :host([data-a11y-contrast="true"]) #student-signature,
    :host([data-a11y-contrast="true"]) #review-signature {
      background: #ffffff !important;
      border: 2px solid #ffd400 !important;
    }
  `;

  function ensureDocStyle() {
    let styleEl = document.getElementById('phantom-a11y-doc-style');
    if (!styleEl) {
      styleEl = document.createElement('style');
      styleEl.id = 'phantom-a11y-doc-style';
      styleEl.textContent = DOC_CSS;
      (document.head || document.documentElement).appendChild(styleEl);
    }
  }

  const pausedMedia = new WeakSet();

  function enforceMediaPause(rootNode, shouldPause) {
    if (!rootNode || typeof rootNode.querySelectorAll !== 'function') return;
    const mediaList = rootNode.querySelectorAll('video, audio');
    for (const media of mediaList) {
      if (shouldPause) {
        if (media.autoplay) {
          media.dataset.a11yAutoplay = '1';
          media.autoplay = false;
        }
        if (!media.paused) {
          media.pause();
        }
        if (!pausedMedia.has(media)) {
          pausedMedia.add(media);
          media.addEventListener('play', () => {
            if (state.pauseMotion && !media.paused) {
              media.pause();
            }
          });
        }
      } else if (media.dataset.a11yAutoplay === '1') {
        media.autoplay = true;
        delete media.dataset.a11yAutoplay;
      }
    }
  }

  function syncExplorerShadow() {
    const explorerHost = document.getElementById('phantom-transfer');
    if (!explorerHost || !explorerHost.shadowRoot) return;
    const sr = explorerHost.shadowRoot;
    let styleEl = sr.getElementById('phantom-a11y-shadow-style');
    if (!styleEl) {
      styleEl = document.createElement('style');
      styleEl.id = 'phantom-a11y-shadow-style';
      styleEl.textContent = EXPLORER_SHADOW_CSS;
      sr.appendChild(styleEl);
    }
    explorerHost.setAttribute('data-a11y-dark', String(state.darkMode));
    explorerHost.setAttribute('data-a11y-contrast', String(state.highContrast));
    explorerHost.setAttribute('data-a11y-pause', String(state.pauseMotion));
    if (state.textScale !== 100) {
      explorerHost.setAttribute('data-a11y-zoom', 'active');
      explorerHost.style.setProperty('--phantom-a11y-zoom', String(state.textScale / 100));
    } else {
      explorerHost.removeAttribute('data-a11y-zoom');
      explorerHost.style.removeProperty('--phantom-a11y-zoom');
    }
    enforceMediaPause(sr, state.pauseMotion);
  }

  let widgetHost = null;
  let widgetRoot = null;
  let widgetRefs = null;

  function isDefaultState(s) {
    return (
      s.textScale === DEFAULTS.textScale &&
      !s.darkMode &&
      !s.highContrast &&
      !s.pauseMotion
    );
  }

  function syncWidgetUI() {
    if (!widgetHost || !widgetRefs) return;
    widgetHost.setAttribute('data-widget-dark', String(state.darkMode));
    widgetHost.setAttribute('data-widget-contrast', String(state.highContrast));
    widgetHost.setAttribute('data-widget-pause', String(state.pauseMotion));

    const active = !isDefaultState(state);
    widgetRefs.badge.hidden = !active;
    widgetRefs.scaleValue.textContent = state.textScale + '%';
    widgetRefs.decBtn.disabled = state.textScale <= MIN_SCALE;
    widgetRefs.incBtn.disabled = state.textScale >= MAX_SCALE;
    widgetRefs.darkSwitch.setAttribute('aria-checked', String(state.darkMode));
    widgetRefs.contrastSwitch.setAttribute('aria-checked', String(state.highContrast));
    widgetRefs.pauseSwitch.setAttribute('aria-checked', String(state.pauseMotion));
    widgetRefs.resetBtn.disabled = !active;
  }

  function applyState(announcement) {
    ensureDocStyle();
    const html = document.documentElement;
    html.setAttribute('data-a11y-dark', String(state.darkMode));
    html.setAttribute('data-a11y-contrast', String(state.highContrast));
    html.setAttribute('data-a11y-pause', String(state.pauseMotion));

    if (state.textScale !== 100) {
      html.setAttribute('data-a11y-zoom', 'active');
      html.style.setProperty('--phantom-a11y-zoom', String(state.textScale / 100));
    } else {
      html.removeAttribute('data-a11y-zoom');
      html.style.removeProperty('--phantom-a11y-zoom');
    }

    enforceMediaPause(document, state.pauseMotion);
    syncExplorerShadow();
    syncWidgetUI();

    if (announcement && widgetRefs) {
      widgetRefs.status.textContent = announcement;
    }
  }

  function updateState(partial, announcement) {
    state = sanitizeState({ ...state, ...partial });
    saveSettings(state);
    applyState(announcement);
  }

  function ensureHostOrder() {
    if (!widgetHost) return;
    if (document.documentElement.lastElementChild !== widgetHost) {
      document.documentElement.appendChild(widgetHost);
    }
  }

  function mountWidget() {
    if (document.getElementById('phantom-a11y-host')) return;

    widgetHost = document.createElement('div');
    widgetHost.id = 'phantom-a11y-host';
    widgetHost.style.cssText = 'position:fixed;inset:auto 0 0 auto;z-index:2147483647;pointer-events:none;';
    widgetRoot = widgetHost.attachShadow({ mode: 'open' });

    widgetRoot.innerHTML = `
      <style>
        :host {
          --brand-red: #b82035;
          --brand-red-hover: #981d2c;
          --brand-ink: #20292c;
          --brand-paper: #f7f5f1;
          --brand-panel: #ffffff;
          --brand-line: #deddd9;
          --brand-muted: #59666c;
          --brand-focus: #d76b76;
          font-family: Arial, Helvetica, sans-serif;
          font-size: 14px;
          line-height: 1.45;
          color: var(--brand-ink);
          pointer-events: none;
        }

        :host([data-widget-dark="true"]) {
          --brand-panel: #1d2427;
          --brand-paper: #252e32;
          --brand-line: #354147;
          --brand-ink: #f3f5f6;
          --brand-muted: #b4c0c7;
        }

        :host([data-widget-contrast="true"]) {
          --brand-panel: #000000;
          --brand-paper: #000000;
          --brand-line: #ffffff;
          --brand-ink: #ffffff;
          --brand-muted: #ffffff;
          --brand-focus: #ffd400;
        }

        :host([data-widget-pause="true"]) *,
        :host([data-widget-pause="true"]) *::before,
        :host([data-widget-pause="true"]) *::after {
          transition: none !important;
          animation: none !important;
        }

        * {
          box-sizing: border-box;
        }

        [hidden] {
          display: none !important;
        }

        .a11y-wrap {
          position: fixed;
          right: 20px;
          bottom: 20px;
          z-index: 2147483647;
          display: flex;
          flex-direction: column;
          align-items: flex-end;
          gap: 12px;
          pointer-events: none;
        }

        .a11y-trigger,
        .a11y-panel {
          pointer-events: auto;
        }

        .a11y-trigger {
          display: inline-flex;
          align-items: center;
          gap: 9px;
          padding: 11px 16px;
          border-radius: 999px;
          border: 2px solid #ffffff;
          background: var(--brand-red);
          color: #ffffff;
          font: 700 13px/1.2 Arial, Helvetica, sans-serif;
          letter-spacing: 0.2px;
          cursor: pointer;
          box-shadow: 0 8px 24px rgba(32, 41, 44, 0.28);
          transition: background 0.18s, transform 0.18s;
          position: relative;
        }

        .a11y-trigger:hover {
          background: var(--brand-red-hover);
          transform: translateY(-2px);
        }

        .a11y-trigger:focus-visible,
        .a11y-panel button:focus-visible {
          outline: 3px solid var(--brand-focus);
          outline-offset: 3px;
        }

        .a11y-trigger svg {
          width: 18px;
          height: 18px;
          flex-shrink: 0;
        }

        .a11y-active-dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background: #ffd400;
          border: 1px solid #20292c;
        }

        .a11y-panel {
          width: min(340px, calc(100vw - 32px));
          max-height: calc(100vh - 104px);
          overflow-y: auto;
          background: var(--brand-panel);
          color: var(--brand-ink);
          border: 1px solid var(--brand-line);
          border-radius: 12px;
          box-shadow: 0 18px 44px rgba(32, 41, 44, 0.26);
        }

        :host([data-widget-contrast="true"]) .a11y-panel {
          border: 2px solid #ffffff;
          box-shadow: none;
        }

        .a11y-header {
          display: flex;
          align-items: flex-start;
          justify-content: space-between;
          gap: 12px;
          padding: 14px 16px;
          background: #20292c;
          color: #ffffff;
          border-top: 4px solid var(--brand-red);
          border-radius: 11px 11px 0 0;
        }

        :host([data-widget-contrast="true"]) .a11y-header {
          background: #000000;
          border-bottom: 2px solid #ffffff;
        }

        .a11y-header h2 {
          margin: 0;
          font-size: 16px;
          font-weight: 700;
          letter-spacing: -0.2px;
        }

        .a11y-header p {
          margin: 2px 0 0;
          font-size: 11px;
          color: #c9cdce;
        }

        .a11y-close {
          background: transparent;
          border: 1px solid rgba(255, 255, 255, 0.35);
          border-radius: 6px;
          color: #ffffff;
          width: 30px;
          height: 30px;
          display: grid;
          place-items: center;
          font-size: 18px;
          line-height: 1;
          cursor: pointer;
          flex-shrink: 0;
        }

        .a11y-close:hover {
          background: rgba(255, 255, 255, 0.14);
        }

        .a11y-body {
          padding: 14px 16px 16px;
          display: grid;
          gap: 12px;
        }

        .a11y-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding-bottom: 12px;
          border-bottom: 1px solid var(--brand-line);
        }

        .a11y-row-text strong {
          display: block;
          font-size: 13px;
          font-weight: 700;
        }

        .a11y-row-text span {
          display: block;
          font-size: 11px;
          color: var(--brand-muted);
          margin-top: 2px;
        }

        .a11y-stepper {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          flex-shrink: 0;
        }

        .a11y-step-btn {
          width: 32px;
          height: 32px;
          border-radius: 6px;
          border: 1px solid var(--brand-line);
          background: var(--brand-paper);
          color: var(--brand-ink);
          font: 700 13px/1 Arial, Helvetica, sans-serif;
          cursor: pointer;
        }

        .a11y-step-btn:hover:not(:disabled) {
          border-color: var(--brand-red);
          color: var(--brand-red);
        }

        .a11y-step-btn:disabled {
          opacity: 0.45;
          cursor: not-allowed;
        }

        .a11y-scale-readout {
          min-width: 42px;
          text-align: center;
          font-size: 12px;
          font-weight: 700;
        }

        .a11y-switch {
          position: relative;
          width: 46px;
          height: 26px;
          border-radius: 999px;
          border: 1px solid var(--brand-line);
          background: #cdd4d8;
          cursor: pointer;
          flex-shrink: 0;
          padding: 0;
          transition: background 0.18s, border-color 0.18s;
        }

        :host([data-widget-dark="true"]) .a11y-switch {
          background: #354147;
        }

        :host([data-widget-contrast="true"]) .a11y-switch {
          background: #000000;
          border: 2px solid #ffffff;
        }

        .a11y-switch::after {
          content: '';
          position: absolute;
          top: 2px;
          left: 2px;
          width: 20px;
          height: 20px;
          border-radius: 50%;
          background: #ffffff;
          box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25);
          transition: transform 0.18s;
        }

        :host([data-widget-contrast="true"]) .a11y-switch::after {
          top: 1px;
          left: 1px;
        }

        .a11y-switch[aria-checked="true"] {
          background: var(--brand-red);
          border-color: var(--brand-red);
        }

        :host([data-widget-contrast="true"]) .a11y-switch[aria-checked="true"] {
          border-color: #ffffff;
        }

        .a11y-switch[aria-checked="true"]::after {
          transform: translateX(20px);
        }

        .a11y-reset {
          width: 100%;
          padding: 10px 14px;
          border-radius: 7px;
          border: 1px solid var(--brand-line);
          background: var(--brand-paper);
          color: var(--brand-ink);
          font: 700 13px/1.2 Arial, Helvetica, sans-serif;
          cursor: pointer;
          transition: background 0.18s, border-color 0.18s;
        }

        .a11y-reset:hover:not(:disabled) {
          border-color: var(--brand-red);
          color: var(--brand-red);
        }

        .a11y-reset:disabled {
          opacity: 0.5;
          cursor: default;
        }

        :host([data-widget-contrast="true"]) .a11y-reset {
          border: 2px solid #ffffff;
        }

        .a11y-status {
          min-height: 16px;
          margin: 0;
          font-size: 11px;
          color: var(--brand-muted);
          text-align: center;
        }

        @media (max-width: 480px) {
          .a11y-wrap {
            right: 14px;
            bottom: 14px;
          }

          .a11y-trigger {
            padding: 10px 13px;
            font-size: 12px;
          }
        }
      </style>
      <div class="a11y-wrap">
        <section
          id="a11y-panel"
          class="a11y-panel"
          role="dialog"
          aria-modal="false"
          aria-labelledby="a11y-title"
          hidden
        >
          <div class="a11y-header">
            <div>
              <h2 id="a11y-title">Accessibility</h2>
              <p>Phantom Transfer display controls</p>
            </div>
            <button
              id="a11y-close"
              class="a11y-close"
              type="button"
              aria-label="Close accessibility menu"
            >&times;</button>
          </div>
          <div class="a11y-body">
            <div class="a11y-row">
              <div class="a11y-row-text">
                <strong>Text Size</strong>
                <span>Scale page text (90%&ndash;140%)</span>
              </div>
              <div class="a11y-stepper" role="group" aria-label="Text size">
                <button
                  id="a11y-dec"
                  class="a11y-step-btn"
                  type="button"
                  aria-label="Decrease text size"
                >A&minus;</button>
                <span id="a11y-scale" class="a11y-scale-readout" aria-live="off">100%</span>
                <button
                  id="a11y-inc"
                  class="a11y-step-btn"
                  type="button"
                  aria-label="Increase text size"
                >A+</button>
              </div>
            </div>

            <div class="a11y-row">
              <div class="a11y-row-text">
                <strong id="a11y-dark-label">Dark Mode</strong>
                <span>Charcoal theme for low light</span>
              </div>
              <button
                id="a11y-dark"
                class="a11y-switch"
                type="button"
                role="switch"
                aria-checked="false"
                aria-labelledby="a11y-dark-label"
              ></button>
            </div>

            <div class="a11y-row">
              <div class="a11y-row-text">
                <strong id="a11y-contrast-label">High Contrast</strong>
                <span>Crisp borders &amp; maximum contrast</span>
              </div>
              <button
                id="a11y-contrast"
                class="a11y-switch"
                type="button"
                role="switch"
                aria-checked="false"
                aria-labelledby="a11y-contrast-label"
              ></button>
            </div>

            <div class="a11y-row">
              <div class="a11y-row-text">
                <strong id="a11y-pause-label">Pause Animations / Videos</strong>
                <span>Disable motion &amp; pause media</span>
              </div>
              <button
                id="a11y-pause"
                class="a11y-switch"
                type="button"
                role="switch"
                aria-checked="false"
                aria-labelledby="a11y-pause-label"
              ></button>
            </div>

            <button id="a11y-reset" class="a11y-reset" type="button">
              Reset to Defaults
            </button>
            <p id="a11y-status" class="a11y-status" role="status" aria-live="polite"></p>
          </div>
        </section>

        <button
          id="a11y-trigger"
          class="a11y-trigger"
          type="button"
          aria-expanded="false"
          aria-controls="a11y-panel"
          aria-haspopup="dialog"
          title="Accessibility options"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="10"></circle>
            <circle cx="12" cy="7.5" r="1" fill="currentColor" stroke="none"></circle>
            <path d="M7.5 10.5h9"></path>
            <path d="M12 10.5v4.2"></path>
            <path d="M9.5 18l2.5-3.3 2.5 3.3"></path>
          </svg>
          <span>Accessibility</span>
          <span id="a11y-badge" class="a11y-active-dot" hidden aria-hidden="true"></span>
        </button>
      </div>
    `;

    const $ = id => widgetRoot.getElementById(id);
    widgetRefs = {
      panel: $('a11y-panel'),
      trigger: $('a11y-trigger'),
      closeBtn: $('a11y-close'),
      decBtn: $('a11y-dec'),
      incBtn: $('a11y-inc'),
      scaleValue: $('a11y-scale'),
      darkSwitch: $('a11y-dark'),
      contrastSwitch: $('a11y-contrast'),
      pauseSwitch: $('a11y-pause'),
      resetBtn: $('a11y-reset'),
      badge: $('a11y-badge'),
      status: $('a11y-status')
    };

    function setOpen(open) {
      widgetRefs.panel.hidden = !open;
      widgetRefs.trigger.setAttribute('aria-expanded', String(open));
      if (open) {
        widgetRefs.closeBtn.focus();
      }
    }

    widgetRefs.trigger.addEventListener('click', () => {
      setOpen(widgetRefs.panel.hidden);
    });

    widgetRefs.closeBtn.addEventListener('click', () => {
      setOpen(false);
      widgetRefs.trigger.focus();
    });

    widgetRefs.decBtn.addEventListener('click', () => {
      const next = Math.max(MIN_SCALE, state.textScale - SCALE_STEP);
      updateState({ textScale: next }, 'Text size set to ' + next + '%.');
    });

    widgetRefs.incBtn.addEventListener('click', () => {
      const next = Math.min(MAX_SCALE, state.textScale + SCALE_STEP);
      updateState({ textScale: next }, 'Text size set to ' + next + '%.');
    });

    widgetRefs.darkSwitch.addEventListener('click', () => {
      const next = !state.darkMode;
      updateState({ darkMode: next }, next ? 'Dark mode enabled.' : 'Dark mode disabled.');
    });

    widgetRefs.contrastSwitch.addEventListener('click', () => {
      const next = !state.highContrast;
      updateState({ highContrast: next }, next ? 'High contrast enabled.' : 'High contrast disabled.');
    });

    widgetRefs.pauseSwitch.addEventListener('click', () => {
      const next = !state.pauseMotion;
      updateState(
        { pauseMotion: next },
        next ? 'Animations and videos paused.' : 'Animations and videos resumed.'
      );
    });

    widgetRefs.resetBtn.addEventListener('click', () => {
      updateState({ ...DEFAULTS }, 'Accessibility settings reset to defaults.');
    });

    document.addEventListener('click', event => {
      if (widgetRefs.panel.hidden) return;
      const path = event.composedPath ? event.composedPath() : [];
      if (!path.includes(widgetHost)) {
        setOpen(false);
      }
    });

    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !widgetRefs.panel.hidden) {
        setOpen(false);
        widgetRefs.trigger.focus();
      }
    });

    document.documentElement.appendChild(widgetHost);
    applyState('');
  }

  // Apply stored preferences immediately and keep Explorer Shadow DOM synced.
  applyState('');

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mountWidget, { once: true });
  } else {
    mountWidget();
  }

  // Watch for dynamic Explorer Shadow DOM mounting or media elements.
  const observer = new MutationObserver(mutations => {
    let hasAddedElements = false;
    for (const m of mutations) {
      for (const node of m.addedNodes) {
        if (node.nodeType === 1) {
          hasAddedElements = true;
          break;
        }
      }
      if (hasAddedElements) break;
    }
    if (!hasAddedElements) return;
    ensureHostOrder();
    syncExplorerShadow();
    if (state.pauseMotion) {
      enforceMediaPause(document, true);
    }
  });
  observer.observe(document.documentElement, { childList: true, subtree: true });

  window.addEventListener('storage', event => {
    if (event.key === STORAGE_KEY) {
      state = loadSettings();
      applyState('');
    }
  });
})();
