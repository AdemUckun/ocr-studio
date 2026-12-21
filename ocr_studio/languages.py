"""Supported UI languages and built-in OCR model mappings."""
LANGUAGE_LABELS = {
    'tr': 'Türkçe', 'en': 'English', 'de': 'Deutsch', 'fr': 'Français',
    'es': 'Español', 'it': 'Italiano', 'pt': 'Português', 'ru': 'Русский',
    'zh': '中文 (简体)', 'ja': '日本語', 'ko': '한국어',
}
TESSERACT_LANGS = {'tr':'tur', 'en':'eng', 'de':'deu', 'fr':'fra', 'es':'spa', 'it':'ita', 'pt':'por', 'ru':'rus', 'zh':'chi_sim', 'ja':'jpn', 'ko':'kor'}
PADDLE_MODELS = {'en': 'en_PP-OCRv5_mobile_rec', 'ru': 'cyrillic_PP-OCRv5_mobile_rec', 'zh': 'PP-OCRv5_server_rec', 'ja': 'PP-OCRv5_server_rec', 'ko': 'korean_PP-OCRv5_mobile_rec'}
def paddle_model(lang):
    return PADDLE_MODELS.get(lang, 'latin_PP-OCRv5_mobile_rec')
