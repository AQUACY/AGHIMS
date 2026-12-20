/**
 * Parse GHIMS / ClaimIT unparsed prescription text.
 * Dose, frequency, and duration on the import screen are a staff check.
 * ClaimIT reads the unparsed line.
 */

const DOSE_UNIT = 'mg|mcg|µg|ug|g|mls|ml|l|iu|units?|%|mmol|tabs?|caps?|puffs?|drops?';
const DOSE_RE = new RegExp(`^(\\d+(?:\\.\\d+)?)(?:\\s*(${DOSE_UNIT}))?\\b`, 'i');
const DURATION_TAIL_RE = /(?:[x×]\s*|\bfor\s+)?(\d+(?:\.\d+)?)\s*(days?|weeks?|months?|hours?|hrs?)\s*$/i;
const STAT_RE = /\b(stat|start)\b/i;
const ROUTE_OR_FREQ_RE = /\b(stat|start|once|daily|od|bd|bds|bid|tds|tid|qid|qds|prn|hourly|mane|nocte|oral|iv|im|sc|topical|pessary)\b/i;
const CLOCK_SCHEDULE_RE = /\d+\s*,\s*\d+|\b\d+\s*hr\b/i;

function compact(text) {
  return String(text || '').trim().replace(/\s+/g, ' ');
}

function normalizeDurationUnit(amount, unit) {
  const unitL = String(unit || '').toLowerCase();
  if (unitL.startsWith('day')) return `${amount} days`;
  if (unitL.startsWith('week')) return unitL.endsWith('s') ? `${amount} ${unitL}` : `${amount} weeks`;
  if (unitL.startsWith('month')) return unitL.endsWith('s') ? `${amount} ${unitL}` : `${amount} months`;
  if (['hr', 'hrs', 'hour', 'hours'].includes(unitL)) return amount === '1' ? '1 hour' : `${amount} hours`;
  return `${amount} ${unit}`;
}

function extractDuration(text) {
  const match = String(text || '').match(DURATION_TAIL_RE);
  if (!match) return { remainder: String(text || '').trim().replace(/^,|,$/g, '').trim(), duration: '' };
  const duration = normalizeDurationUnit(match[1], match[2]);
  let remainder = String(text || '').slice(0, match.index).trim().replace(/^,|,$/g, '').trim();
  remainder = remainder.replace(/[x×]\s*$/i, '').trim().replace(/^,|,$/g, '').trim();
  return { remainder, duration };
}

function extractDose(text) {
  const raw = String(text || '').trim();
  const match = raw.match(DOSE_RE);
  if (!match) return { dose: '', rest: raw };
  const dose = match[0].trim();
  const rest = raw.slice(match[0].length).trim().replace(/^,|,$/g, '').trim();
  return { dose, rest };
}

export function isTrickyUnparsed(text) {
  const value = compact(text);
  if (!value) return false;
  if ((value.match(/,/g) || []).length >= 2) return true;
  const { dose, rest } = extractDose(value);
  const { remainder: body } = extractDuration(dose ? rest : value);
  if (body.includes(',')) return true;
  if (CLOCK_SCHEDULE_RE.test(body) && !ROUTE_OR_FREQ_RE.test(body)) return true;
  return false;
}

export function isFreetextDose(text) {
  const value = compact(text);
  if (!value) return false;
  const { dose } = extractDose(value);
  return !dose;
}

export function isExceptionUnparsed(text) {
  return isTrickyUnparsed(text) || isFreetextDose(text);
}

export function unparsedIsReady(text) {
  return Boolean(compact(text));
}

export function normalizeUnparsedPrescription(text) {
  const value = compact(text);
  if (!value) return '';
  if (isExceptionUnparsed(value)) {
    return value;
  }

  const { dose, rest } = extractDose(value);
  if (!dose) return value;

  let { remainder: body, duration } = extractDuration(rest || value);
  if (rest && body === value) {
    const extracted = extractDuration(value);
    body = extracted.remainder;
    duration = extracted.duration;
    if (body.startsWith(dose)) body = body.slice(dose.length).trim().replace(/^,|,$/g, '').trim();
  }

  let frequency = body.trim().replace(/^,|,$/g, '').trim();
  if (STAT_RE.test(value) && !duration) {
    duration = '1 days';
    if (!frequency) frequency = 'STAT';
    else if (!STAT_RE.test(frequency)) frequency = `${frequency} STAT`.trim();
  }

  if (frequency && duration) return `${dose}, ${frequency} X ${duration}`;
  if (frequency) return `${dose}, ${frequency}`;
  if (duration) return `${dose} X ${duration}`;
  return dose;
}

export function parseUnparsedPrescription(text) {
  const original = compact(text);
  const normalized = normalizeUnparsedPrescription(original);
  const tricky = isExceptionUnparsed(original) || isExceptionUnparsed(normalized);
  const result = {
    dose: '',
    frequency: '',
    duration: '',
    unparsed: normalized || original,
    tricky,
    ready: unparsedIsReady(normalized || original),
  };
  if (!original || tricky) return result;

  const { dose, rest } = extractDose(normalized || original);
  const { remainder: body, duration } = extractDuration(rest);
  let frequency = body.trim().replace(/^,|,$/g, '').trim();
  let nextDuration = duration;
  if (STAT_RE.test(normalized || original)) {
    if (!frequency) frequency = 'STAT';
    if (!nextDuration) nextDuration = '1 days';
  }
  result.dose = dose;
  result.frequency = frequency;
  result.duration = nextDuration;
  return result;
}

export function buildUnparsedFromFields(dose, frequency, duration) {
  const nextDose = compact(dose);
  const nextFrequency = compact(frequency);
  let nextDuration = compact(duration);
  if (nextDuration) {
    const dayBased = nextDuration.match(/^(\d+(?:\.\d+)?)\s*day(?:s)?$/i);
    if (dayBased) nextDuration = `${dayBased[1]} days`;
    else if (/^\d+(?:\.\d+)?$/.test(nextDuration)) nextDuration = `${nextDuration} days`;
  }
  if (nextDose && nextFrequency && nextDuration) return `${nextDose}, ${nextFrequency} X ${nextDuration}`;
  if (nextDose && nextFrequency) return `${nextDose}, ${nextFrequency}`;
  if (nextDose && nextDuration) return `${nextDose} X ${nextDuration}`;
  return nextDose || nextFrequency || nextDuration;
}

export function hydratePrescription(prescription) {
  const pres = { ...(prescription || {}) };
  let dose = compact(pres.dose);
  let frequency = compact(pres.frequency);
  let duration = compact(pres.duration);
  let unparsed = compact(pres.unparsed);

  if (!unparsed && (dose || frequency || duration)) {
    unparsed = buildUnparsedFromFields(dose, frequency, duration);
  }

  const parsed = parseUnparsedPrescription(unparsed);
  if (parsed.unparsed) unparsed = parsed.unparsed;

  if (parsed.tricky) {
    return {
      ...pres,
      dose,
      frequency,
      duration,
      unparsed: compact(pres.unparsed) || unparsed,
      tricky: true,
    };
  }

  if (!dose) dose = parsed.dose;
  if (!frequency) frequency = parsed.frequency;
  if (!duration) duration = parsed.duration;
  if (unparsed && dose && frequency && duration) {
    unparsed = parsed.unparsed || buildUnparsedFromFields(dose, frequency, duration);
  }

  return {
    ...pres,
    dose,
    frequency,
    duration,
    unparsed,
    tricky: false,
  };
}

export function prescriptionReadyForFinalize(prescription) {
  const pres = hydratePrescription(prescription);
  if (unparsedIsReady(pres.unparsed || '')) return true;
  return Boolean(compact(pres.dose) && compact(pres.frequency) && compact(pres.duration));
}

export function isTrickyMedicine(med) {
  return isExceptionUnparsed(med?.prescription?.unparsed);
}
