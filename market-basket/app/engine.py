"""Mesin rekomendasi Market Basket (Apriori).

'Model' Apriori berupa tabel aturan (artifacts/rules.json) hasil notebook.
Logika recommend() sama persis dengan fungsi di notebook: skor = confidence x lift.
"""
import json
import os
from pathlib import Path

DEFAULT_ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "artifacts"


class MBAEngine:
    def __init__(self, artifact_dir=None):
        art = Path(artifact_dir or os.getenv("ARTIFACT_DIR") or DEFAULT_ARTIFACT_DIR)
        self.config = json.loads((art / "model_config.json").read_text(encoding="utf-8"))
        self.catalog = json.loads((art / "item_catalog.json").read_text(encoding="utf-8"))
        n_baskets = self.config["n_baskets_train"]
        self.rules = []
        for r in json.loads((art / "rules.json").read_text(encoding="utf-8")):
            self.rules.append({
                **r,
                "antecedents": frozenset(r["antecedents"]),
                "consequents": frozenset(r["consequents"]),
                "support_nota": round(r["support"] * n_baskets),
            })

    # ---------- util ----------
    def is_known(self, kode):
        return kode in self.catalog

    def name(self, kode):
        return self.catalog.get(kode, {}).get("nama", kode)

    def names(self, kodes):
        return " + ".join(self.name(k) for k in sorted(kodes))

    # ---------- rekomendasi ----------
    def recommend(self, basket, k=3):
        """Kembalikan daftar rekomendasi terurut berdasarkan skor (confidence x lift)."""
        basket = frozenset(basket)
        best = {}  # kode -> (skor, aturan)
        for r in self.rules:
            if r["antecedents"] <= basket:
                skor = r["confidence"] * r["lift"]
                for item in r["consequents"] - basket:
                    if item not in best or skor > best[item][0]:
                        best[item] = (skor, r)
        ranked = sorted(best.items(), key=lambda z: -z[1][0])[:k]
        out = []
        for kode, (skor, r) in ranked:
            info = self.catalog.get(kode, {})
            out.append({
                "kode": kode,
                "nama": info.get("nama", kode),
                "kategori": info.get("kategori"),
                "is_jasa": info.get("is_jasa"),
                "skor": round(skor, 4),
                "confidence": r["confidence"],
                "lift": r["lift"],
                "alasan": f"Pelanggan yang membeli {self.names(r['antecedents'])} "
                          f"sering juga membeli {self.name(kode)}",
            })
        return out

    # ---------- daftar aturan ----------
    def list_rules(self, min_support_nota=0, min_confidence=0.0, min_lift=0.0, limit=50):
        sel = [r for r in self.rules
               if r["support_nota"] >= min_support_nota
               and r["confidence"] >= min_confidence and r["lift"] >= min_lift]
        sel.sort(key=lambda r: (-r["lift"], -r["confidence"]))
        return [self._format_rule(r) for r in sel[:limit]]

    def _format_rule(self, r):
        return {
            "jika_beli": sorted(r["antecedents"]),
            "jika_beli_nama": self.names(r["antecedents"]),
            "maka_juga_beli": sorted(r["consequents"]),
            "maka_juga_beli_nama": self.names(r["consequents"]),
            "support_nota": r["support_nota"],
            "confidence": r["confidence"],
            "lift": r["lift"],
        }
