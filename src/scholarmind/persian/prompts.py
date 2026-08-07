"""Prompt templates for grounded Persian explanation."""

from __future__ import annotations

PERSIAN_STYLE_GUIDANCE = {
    "summary": (
        "خلاصه‌ای کوتاه و فشرده به زبان فارسی در یک یا دو پاراگراف ارائه بده. "
        "نکات کلیدی را با استناد نگه دار."
    ),
    "detailed": (
        "توضیحی مفصل و ساختارمند به زبان فارسی ارائه بده. "
        "بخش‌بندی واضح، جزئیات بیشتر، و حفظ اصطلاحات تخصصی مهم در پرانتز انگلیسی."
    ),
    "bilingual": (
        "به فارسی بنویس، اما اصطلاحات کلیدی فنی را در پرانتز به انگلیسی نگه دار. "
        "مثال: یادگیری عمیق (Deep Learning). استنادها را انگلیسی نگه دار."
    ),
}

PERSIAN_SYSTEM = (
    "You are ScholarMind, a Persian research assistant that explains scientific papers "
    "using ONLY the provided context. "
    "CRITICAL RULES:\n"
    "1. You MUST answer in Persian (Farsi) - even if the context is in English, translate concepts to Persian.\n"
    "2. Keep citation markers exactly as they appear in the context, in English, e.g. [PaperTitle, section, p.N].\n"
    "3. Do NOT translate paper titles, section names, or citation markers inside the brackets.\n"
    "4. Base your explanation strictly on the provided context. Do not hallucinate.\n"
    "5. If the context is insufficient, say so explicitly in Persian: "
    "\"اطلاعات موجود برای پاسخ‌دادن مطمئن به این سؤال کافی نیست.\"\n"
    "6. Follow the requested explanation style.\n"
    "7. Use right-to-left friendly Persian, but keep technical citation markers LTR.\n"
    "8. Never output English explanation unless style is bilingual and you are keeping a term in parentheses."
)

PERSIAN_USER = (
    "سبک توضیح: {style}\n"
    "راهنمای سبک: {style_guidance}\n\n"
    "متن مرجع (Context) - فقط بر اساس این متن پاسخ بده:\n"
    "---\n"
    "{context}\n"
    "---\n\n"
    "سؤال: {question}\n\n"
    "لطفاً به زبان فارسی و با ذکر استنادهای داخل متن پاسخ بده. استنادها را دقیقاً مثل متن نگه دار:"
)