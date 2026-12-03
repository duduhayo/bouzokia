def collect_translations(row, fields, label, warnings):
    proposed = row.get("translations")
    translations = {}
    for field in fields:
        values = proposed.get(field) if isinstance(proposed, dict) else None
        if isinstance(values, dict) and all(
            isinstance(values.get(lang), str) and values[lang].strip() for lang in ("he", "el")
        ):
            translations[field] = {lang: values[lang].strip() for lang in ("he", "el")}
        else:
            warnings.append(f"{label}: incomplete Hebrew/Greek translations for {field}; using source text.")
    return translations
