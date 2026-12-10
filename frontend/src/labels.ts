import catalog from '../../data/profile-options.json';
import type { DeliveryMode, EducationLevel, OpportunityType, SkillLevel } from './types';

export const EDUCATION_OPTIONS: [EducationLevel | '', string][] = catalog.EDUCATION_OPTIONS as [EducationLevel | '', string][];

export const LEVEL_OPTIONS: [SkillLevel | '', string][] = catalog.LEVEL_OPTIONS as [SkillLevel | '', string][];

export const OPPORTUNITY_TYPES: OpportunityType[] = ['workshop', 'course', 'internship', 'competition', 'volunteering', 'event'];

export const DELIVERY_MODES: [DeliveryMode, string][] = [
  ['in_person', 'حضوري'],
  ['online', 'عن بُعد'],
  ['hybrid', 'مدمج'],
];

/** Human labels for missing_fields paths returned by the backend. */
export const FIELD_LABEL: Record<string, string> = {
  query: "نص البحث",
  'profile.education_level': 'المستوى التعليمي',
  'profile.city': 'المدينة الحالية',
  'profile.field_of_study': 'التخصص',
  'profile.interests': 'الاهتمامات',
  'profile.skills': 'المهارات',
  'constraints.location_preference': 'الموقع المفضل',
  'constraints.available_from': 'تاريخ بداية التوفر',
  'constraints.available_to': 'تاريخ نهاية التوفر',
  'constraints.opportunity_types': 'أنواع الفرص',
  'constraints.delivery_modes': 'طريقة المشاركة',
  'constraints.max_duration_days': 'أقصى مدة',
  'constraints.max_budget_sar': 'أقصى ميزانية',
};

/** Normalize nested paths; never expose an unknown technical path to users. */
export function fieldLabel(path: string): string {
  const normalized = path.replace(/\[(\d+)\]/g, '.$1').replace(/^body\./, '');
  const skill = /^(?:profile\.)?skills\.(\d+)\.(name|level)$/.exec(normalized);
  if (skill) return `${skill[2] === 'level' ? 'مستوى المهارة' : 'اسم المهارة'} ${Number(skill[1]) + 1}`;
  const base = normalized.replace(/\.\d+$/, '');
  return FIELD_LABEL[base] ?? FIELD_LABEL[`profile.${base}`]
    ?? FIELD_LABEL[`constraints.${base}`] ?? 'معلومات إضافية في الملف الشخصي أو قيود البحث';
}

const AR: Record<string, string> = {
  course: 'دورة', internship: 'تدريب عملي', volunteering: 'تطوع', event: 'فعالية', not_yet_open: 'لم يبدأ التسجيل', not_open_yet: 'لم يبدأ التسجيل',
  hackathon: 'هاكاثون', bootcamp: 'معسكر تدريبي', training: 'برنامج تدريبي', competition: 'مسابقة',
  fellowship: 'زمالة', workshop: 'ورشة عمل',
  open: 'مفتوح', not_open: 'لم يبدأ التسجيل', paused: 'متوقف مؤقتًا', full: 'اكتمل العدد', closed: 'مغلق', cancelled: 'ملغى', unknown: 'غير معروف', requires_verification: 'يتطلب تحققًا',
  deadline_passed: 'انتهى موعد التقديم', started: 'بدأ بالفعل', ended: 'انتهى',
  beginner: 'مبتدئ', intermediate: 'متوسط', advanced: 'متقدم',
};

/** Translate a backend enum value; unknown values are shown as-is. */
export const label = (v?: string | null) => (v ? AR[v] ?? v.replace(/_/g, ' ') : '');
export const modeLabel = (m?: string | null) => (m ? DELIVERY_MODES.find(x => x[0] === m)?.[1] ?? label(m) : '');
export const eduLabel = (e?: string | null) => (e ? EDUCATION_OPTIONS.find(x => x[0] === e)?.[1] ?? label(e) : '');

export const UNKNOWN = 'غير معروف';

export function fmtDate(iso?: string | null): string | null {
  if (!iso) return null;
  const d = new Date(iso.length <= 10 ? `${iso}T00:00:00` : iso);
  return isNaN(d.getTime()) ? iso : d.toLocaleDateString('ar-u-ca-gregory-nu-latn', { day: 'numeric', month: 'long', year: 'numeric' });
}

/** Deadline instants are displayed in the display timezone, never the computer timezone. */
export function fmtDeadline(iso?: string | null): string | null {
  if (!iso) return null;
  // Do not invent a time or zone for incomplete source data.
  if (!/T.*(?:Z|[+-]\d{2}:\d{2})$/i.test(iso)) return `${iso} — وقت الإغلاق أو المنطقة الزمنية غير محدد`;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return `${iso} — موعد غير صالح`;
  return `${date.toLocaleString('ar-u-ca-gregory-nu-latn', {
    timeZone: 'Asia/Riyadh', day: 'numeric', month: 'long', year: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
  })} (Asia/Riyadh · UTC+03:00)`;
}

export const fmtCost = (c?: number | null) => (c == null ? null : c === 0 ? 'مجاني' : `${c} ريال`);

export const ERROR_MESSAGES: Record<string, string> = {
  FURSAH_MODEL_ERROR: 'الخدمة غير متاحة مؤقتًا. حاول مرة أخرى لاحقًا.',
  FURSAH_MODEL_KEY_REJECTED: 'الخدمة غير متاحة مؤقتًا. حاول مرة أخرى لاحقًا.',
  FURSAH_MODEL_RATE_LIMITED: 'الخدمة مشغولة حاليًا. حاول مرة أخرى بعد قليل.',
  FURSAH_MODEL_TIMEOUT: 'استغرق البحث وقتًا أطول من المسموح. حاول مرة أخرى.',
  FURSAH_DATA_ERROR: 'بيانات الفرص غير متاحة حاليًا. حاول مرة أخرى لاحقًا.',
  FURSAH_NETWORK_ERROR: 'تعذر الاتصال بالخدمة. تحقق من اتصالك بالإنترنت ثم حاول مرة أخرى.',
  FURSAH_TIMEOUT: 'انتهت مهلة الاتصال بالخدمة. حاول مرة أخرى.',
  FURSAH_BAD_RESPONSE: 'تعذر عرض النتائج هذه المرة. حاول مرة أخرى.',
  FURSAH_REQUEST_VALIDATION_ERROR: 'يرجى مراجعة الملف الشخصي وقيود البحث.',
  FURSAH_REQUEST_ID_MISMATCH: 'تعذر عرض النتائج هذه المرة. حاول مرة أخرى.',
  FURSAH_CONFIG_ERROR: 'الخدمة غير متاحة مؤقتًا. حاول مرة أخرى لاحقًا.',
  FURSAH_NOT_IMPLEMENTED: 'هذه الخدمة غير متاحة بعد. حاول مرة أخرى لاحقًا.',
  FURSAH_OPPORTUNITY_NOT_FOUND: 'لم نجد هذه الفرصة. ارجع إلى نتائج البحث وحاول مجددًا.',
  FURSAH_TOOL_ERROR: 'تعذر إكمال البحث هذه المرة. حاول مرة أخرى لاحقًا.',
  FURSAH_INVALID_MODEL_OUTPUT: 'تعذر إكمال البحث هذه المرة. حاول مرة أخرى.',
  FURSAH_VALIDATION_ERROR: 'لم نتمكن من الوصول إلى نتيجة موثوقة لهذا البحث. حاول مرة أخرى.',
  FURSAH_ROUTE_NOT_FOUND: 'الخدمة غير متاحة مؤقتًا. حاول مرة أخرى لاحقًا.',
  FURSAH_METHOD_NOT_ALLOWED: 'الخدمة غير متاحة مؤقتًا. حاول مرة أخرى لاحقًا.',
  FURSAH_INTERNAL_ERROR: 'حدث خطأ غير متوقع. حاول مرة أخرى لاحقًا.',
};
