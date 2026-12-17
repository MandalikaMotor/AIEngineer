"""Fitur generatif (Side Quest): Gemini menjelaskan aturan Apriori untuk owner.

Gemini HANYA menjelaskan hasil model Apriori. Bila Gemini lambat, error, atau kuota habis,
dipakai penjelasan template (fallback) agar endpoint tetap menjawab.
"""
import json
import os

import httpx

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _rule_sentence(r):
    return (f"Pelanggan yang membeli {r['jika_beli_nama']} cenderung juga membeli {r['maka_juga_beli_nama']} "
            f"({r['confidence']:.0%} dari {r['support_nota']} nota, lift {r['lift']:.1f}x)")


def fallback_explanation(rules):
    if not rules:
        return {"sumber": "fallback",
                "ringkasan": "Belum ada pola belanja yang cukup kuat dengan filter saat ini.",
                "saran_tindakan": [], "aturan_dipakai": []}
    return {
        "sumber": "fallback",
        "ringkasan": "Pola belanja yang paling kuat di bengkel: " + "; ".join(_rule_sentence(r) for r in rules[:3]) + ".",
        "saran_tindakan": [
            f"Pertimbangkan paket {r['jika_beli_nama']} + {r['maka_juga_beli_nama']}" for r in rules[:3]
        ] + ["Pastikan stok barang pada pola di atas selalu tersedia."],
        "aturan_dipakai": rules,
    }


def build_prompt(rules):
    daftar = "\n".join(f"{i}. {_rule_sentence(r)}" for i, r in enumerate(rules, 1))
    return (
        "Kamu asisten untuk owner Bengkel Mandalika Motor (UMKM, bahasa awam, tanpa istilah teknis).\n"
        "Berikut pola belanja hasil analisis keranjang (Apriori) dari nota bengkel:\n"
        f"{daftar}\n\n"
        "Tugas: (1) tulis ringkasan 2-3 kalimat tentang pola utama, "
        "(2) beri 3 saran tindakan konkret (paket bundling, promo, atau pengaturan stok). "
        "Gunakan HANYA data di atas, jangan mengarang angka. "
        'Jawab sebagai JSON: {"ringkasan": "...", "saran_tindakan": ["...", "...", "..."]}'
    )


def call_gemini(prompt, api_key, model, timeout=10.0):
    """Panggil Gemini REST API dan kembalikan dict {ringkasan, saran_tindakan}."""
    resp = httpx.post(
        GEMINI_URL.format(model=model),
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}},
        timeout=timeout,
    )
    resp.raise_for_status()
    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    data = json.loads(text)
    if not isinstance(data.get("ringkasan"), str) or not isinstance(data.get("saran_tindakan"), list):
        raise ValueError("format jawaban Gemini tidak sesuai")
    return {"ringkasan": data["ringkasan"], "saran_tindakan": [str(s) for s in data["saran_tindakan"]]}


_cache = {}


def explain_rules(rules):
    """Penjelasan untuk owner. Hasil di-cache karena aturan hanya berubah saat model diperbarui."""
    key = json.dumps(rules, sort_keys=True)
    if key in _cache:
        return _cache[key]

    result = fallback_explanation(rules)
    api_key = os.getenv("GEMINI_API_KEY")
    if rules and api_key:
        try:
            out = call_gemini(build_prompt(rules), api_key,
                              os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                              timeout=float(os.getenv("GEMINI_TIMEOUT", "10")))
            result = {"sumber": "gemini", **out, "aturan_dipakai": rules}
            _cache[key] = result      # hanya hasil Gemini yang di-cache
        except Exception as exc:      # timeout, kuota, jaringan, JSON rusak -> fallback
            print(f"[explain] Gemini gagal, pakai fallback: {type(exc).__name__}: {exc}")
    return result
