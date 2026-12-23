/**
 * Client-side lazy-loaded password strength estimation via @zxcvbn-ts.
 * - Never sends passwords over the network.
 * - Never logs or persists password values.
 * - Advisory only; backend password policy remains authoritative.
 */

export const STRENGTH_LEVELS = {
  0: {
    score: 0,
    label: "Very Weak",
    fillPercent: 20,
    barClass: "bg-rose-500",
    textClass: "text-rose-600 dark:text-rose-400",
  },
  1: {
    score: 1,
    label: "Weak",
    fillPercent: 40,
    barClass: "bg-orange-500",
    textClass: "text-orange-600 dark:text-orange-400",
  },
  2: {
    score: 2,
    label: "Fair",
    fillPercent: 60,
    barClass: "bg-amber-500",
    textClass: "text-amber-700 dark:text-amber-300",
  },
  3: {
    score: 3,
    label: "Strong",
    fillPercent: 80,
    barClass: "bg-green-500",
    textClass: "text-green-700 dark:text-green-400",
  },
  4: {
    score: 4,
    label: "Very Strong",
    fillPercent: 100,
    barClass: "bg-emerald-500",
    textClass: "text-emerald-700 dark:text-emerald-400",
  },
};

let estimatorPromise = null;

/**
 * Lazy-load @zxcvbn-ts core and English/common dictionaries once.
 */
export function loadPasswordEstimator() {
  if (!estimatorPromise) {
    estimatorPromise = Promise.all([
      import("@zxcvbn-ts/core"),
      import("@zxcvbn-ts/language-common"),
      import("@zxcvbn-ts/language-en"),
    ])
      .then(([core, commonPkg, enPkg]) => {
        const ZxcvbnFactory =
          core.ZxcvbnFactory || core.default?.ZxcvbnFactory;
        const instance = new ZxcvbnFactory({
          translations: enPkg.translations || enPkg.default?.translations,
          graphs:
            commonPkg.adjacencyGraphs || commonPkg.default?.adjacencyGraphs,
          dictionary: {
            ...(commonPkg.dictionary || commonPkg.default?.dictionary || {}),
            ...(enPkg.dictionary || enPkg.default?.dictionary || {}),
          },
        });
        return (pw, userInputs) => instance.check(pw, userInputs);
      })
      .catch((err) => {
        estimatorPromise = null;
        throw err;
      });
  }
  return estimatorPromise;
}

/**
 * Derive non-sensitive context terms (name, email parts) for zxcvbn userInputs.
 */
export function buildUserInputs({ name = "", email = "" } = {}) {
  const terms = new Set();
  const cleanName = String(name || "").trim();
  if (cleanName) {
    terms.add(cleanName);
    for (const part of cleanName.split(/\s+/)) {
      if (part.length >= 2) terms.add(part);
    }
  }
  const cleanEmail = String(email || "").trim();
  if (cleanEmail) {
    terms.add(cleanEmail);
    const [localPart, domainPart] = cleanEmail.split("@");
    if (localPart && localPart.length >= 2) {
      terms.add(localPart);
      for (const token of localPart.split(/[._+-]+/)) {
        if (token.length >= 2) terms.add(token);
      }
    }
    if (domainPart) {
      const domainBase = domainPart.split(".")[0];
      if (domainBase && domainBase.length >= 2) terms.add(domainBase);
    }
  }
  return Array.from(terms);
}

function pickConciseSuggestion(score, feedback, passwordLength, minLength) {
  if (passwordLength > 0 && passwordLength < minLength) {
    return `Use at least ${minLength} characters.`;
  }
  if (score >= 4) {
    return "";
  }
  const rawWarning = String(feedback?.warning || "").trim();
  const rawSuggestion = Array.isArray(feedback?.suggestions)
    ? String(feedback.suggestions[0] || "").trim()
    : "";
  const candidate = rawWarning || rawSuggestion;
  if (candidate) {
    return candidate.endsWith(".") ? candidate : `${candidate}.`;
  }
  if (score < 3) {
    return "Try a longer password or several unrelated words.";
  }
  return "";
}

/**
 * Estimate password strength locally. Returns null when password is empty.
 */
export async function estimatePasswordStrength(
  password,
  userContext = {},
  minLength = 8
) {
  if (!password) {
    return null;
  }
  try {
    const zxcvbn = await loadPasswordEstimator();
    const userInputs = buildUserInputs(userContext);
    const result = zxcvbn(password, userInputs);
    const rawScore = Number(result?.score ?? 0);
    const clampedScore = Math.max(0, Math.min(4, rawScore));
    return {
      score: clampedScore,
      suggestion: pickConciseSuggestion(
        clampedScore,
        result?.feedback,
        password.length,
        minLength
      ),
      meetsMinLength: password.length >= minLength,
      unavailable: false,
    };
  } catch {
    return {
      score: null,
      suggestion: "",
      meetsMinLength: password.length >= minLength,
      unavailable: true,
    };
  }
}
