class MultiLanguageSupport:
    def __init__(self):
        self.translations = {
            "en": {
                "welcome": "Welcome",
                "error": "An error occurred",
                "success": "Operation successful",
                "process": "Processing"
            },
            "tr": {
                "welcome": "Hoş geldiniz",
                "error": "Bir hata oluştu",
                "success": "İşlem başarılı",
                "process": "İşleniyor"
            },
            "code": {
                "welcome": "std::cout << \"Welcome\";",
                "error": "throw std::runtime_error(\"Error\");",
                "success": "return true;",
                "process": "while(processing) {}"
            }
        }
        self.current_lang = "en"

    def set_language(self, lang_code):
        if lang_code in self.translations:
            self.current_lang = lang_code
        else:
            raise ValueError(f"Unsupported language: {lang_code}")

    def get_text(self, key):
        return self.translations[self.current_lang].get(key, key)