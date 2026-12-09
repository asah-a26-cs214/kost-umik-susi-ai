#!/usr/bin/env python3
"""Validasi dataset intent 8 kelas dan pembuatan dataset card.

Pemeriksaan utama:
1. Skema contoh lengkap: text, intent, template_group_id, style, split, source.
2. Delapan kelas intent, minimal 160 contoh, minimal 30 di_luar_konteks.
3. Minimal 15 contoh di_luar_konteks pada split test.
4. Rasio kelas maksimal 1 : 1.5.
5. Tidak ada template_group_id yang muncul di lebih dari satu split.

Jalankan dari root repo:
    python3 -m ai.src.intent.dataset
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from ai.config import ROOT, load_settings

DEFAULT_CARD_PATH = ROOT / "docs" / "INTENT-DATASET-CARD.md"
DEFAULT_SUMMARY_PATH = ROOT / "reports" / "intent_dataset_summary.json"

EXPECTED_INTENTS: tuple[str, ...] = (
    "tanya_harga",
    "tanya_fasilitas",
    "tanya_ketersediaan",
    "tanya_lokasi",
    "tanya_aturan",
    "keluhan",
    "sapaan_umum",
    "di_luar_konteks",
)
EXPECTED_SPLITS: tuple[str, ...] = ("few_shot", "val", "test")
EXPECTED_STYLES: tuple[str, ...] = ("formal", "santai", "slang", "typo")
REQUIRED_FIELDS: tuple[str, ...] = (
    "text",
    "intent",
    "template_group_id",
    "style",
    "split",
    "source",
)
MIN_EXAMPLES = 160
MIN_PER_CLASS = 20
MIN_OUT_OF_CONTEXT = 30
MIN_OUT_OF_CONTEXT_TEST = 15
MAX_CLASS_RATIO = 1.5


def load_dataset(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Dataset intent tidak ditemukan: {path}")
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError("Dataset intent harus berupa object JSON.")
    return payload


def validate(payload: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    examples = payload.get("examples")
    taxonomy = payload.get("taxonomy")

    if not isinstance(examples, list) or not examples:
        return ["Field 'examples' harus berupa list tidak kosong."], {}
    if not isinstance(taxonomy, list):
        errors.append("Field 'taxonomy' harus berupa list.")
        taxonomy = []

    taxonomy_intents = [item.get("intent") for item in taxonomy if isinstance(item, dict)]
    if sorted(taxonomy_intents) != sorted(EXPECTED_INTENTS):
        errors.append(
            "Taksonomi harus berisi tepat 8 intent: "
            + ", ".join(EXPECTED_INTENTS)
            + f". Ditemukan: {taxonomy_intents}."
        )

    seen_texts: dict[str, int] = {}
    group_splits: dict[str, set[str]] = defaultdict(set)
    group_sizes: Counter[str] = Counter()
    class_counts: Counter[str] = Counter()
    split_counts: Counter[str] = Counter()
    class_split_counts: dict[str, Counter[str]] = defaultdict(Counter)
    style_counts: Counter[str] = Counter()
    class_style_counts: dict[str, Counter[str]] = defaultdict(Counter)
    out_of_context_split: Counter[str] = Counter()

    for index, example in enumerate(examples):
        if not isinstance(example, dict):
            errors.append(f"Contoh ke-{index} bukan object.")
            continue

        missing = [field for field in REQUIRED_FIELDS if not str(example.get(field, "")).strip()]
        if missing:
            errors.append(f"Contoh ke-{index} kehilangan field: {', '.join(missing)}.")
            continue

        text = str(example["text"]).strip()
        intent = str(example["intent"]).strip()
        group = str(example["template_group_id"]).strip()
        style = str(example["style"]).strip()
        split = str(example["split"]).strip()

        if text.casefold() in seen_texts:
            errors.append(
                f"Teks duplikat: {text!r} pada contoh ke-{index} dan ke-{seen_texts[text.casefold()]}."
            )
        seen_texts[text.casefold()] = index

        if intent not in EXPECTED_INTENTS:
            errors.append(f"Intent tidak dikenal pada contoh ke-{index}: {intent!r}.")
            continue
        if style not in EXPECTED_STYLES:
            errors.append(f"Style tidak dikenal pada contoh ke-{index}: {style!r}.")
            continue
        if split not in EXPECTED_SPLITS:
            errors.append(f"Split tidak dikenal pada contoh ke-{index}: {split!r}.")
            continue

        group_splits[group].add(split)
        group_sizes[group] += 1
        class_counts[intent] += 1
        split_counts[split] += 1
        class_split_counts[intent][split] += 1
        style_counts[style] += 1
        class_style_counts[intent][style] += 1
        if intent == "di_luar_konteks":
            out_of_context_split[split] += 1

    leaked_groups = {
        group: sorted(splits) for group, splits in group_splits.items() if len(splits) > 1
    }
    if leaked_groups:
        detail = "; ".join(f"{group}: {splits}" for group, splits in sorted(leaked_groups.items()))
        errors.append(f"Template group bocor antar-split: {detail}.")

    weak_groups = {group: size for group, size in group_sizes.items() if size < 2}
    if weak_groups:
        errors.append(
            "Template group harus berisi minimal 2 parafrasa: "
            + ", ".join(sorted(weak_groups))
        )

    total = len(examples)
    if total < MIN_EXAMPLES:
        errors.append(f"Jumlah contoh {total}, minimal {MIN_EXAMPLES}.")
    for intent in EXPECTED_INTENTS:
        if class_counts.get(intent, 0) < MIN_PER_CLASS:
            errors.append(
                f"Kelas {intent} hanya {class_counts.get(intent, 0)} contoh, minimal {MIN_PER_CLASS}."
            )
    if class_counts.get("di_luar_konteks", 0) < MIN_OUT_OF_CONTEXT:
        errors.append(
            f"di_luar_konteks hanya {class_counts.get('di_luar_konteks', 0)}, "
            f"minimal {MIN_OUT_OF_CONTEXT}."
        )
    if out_of_context_split.get("test", 0) < MIN_OUT_OF_CONTEXT_TEST:
        errors.append(
            f"di_luar_konteks pada split test hanya {out_of_context_split.get('test', 0)}, "
            f"minimal {MIN_OUT_OF_CONTEXT_TEST}."
        )

    counts = [class_counts.get(intent, 0) for intent in EXPECTED_INTENTS]
    ratio = (max(counts) / min(counts)) if counts and min(counts) > 0 else float("inf")
    if ratio > MAX_CLASS_RATIO:
        errors.append(
            f"Rasio kelas {ratio:.2f} melebihi batas {MAX_CLASS_RATIO:.2f} "
            f"(terbesar {max(counts)}, terkecil {min(counts)})."
        )

    missing_style_classes = [
        intent
        for intent in EXPECTED_INTENTS
        if any(class_style_counts[intent].get(style, 0) == 0 for style in EXPECTED_STYLES)
    ]

    summary = {
        "dataset_version": payload.get("version"),
        "updated_at": payload.get("updated_at"),
        "is_dummy": payload.get("is_dummy"),
        "total_examples": total,
        "total_groups": len(group_splits),
        "class_counts": {intent: class_counts.get(intent, 0) for intent in EXPECTED_INTENTS},
        "split_counts": {split: split_counts.get(split, 0) for split in EXPECTED_SPLITS},
        "class_split_counts": {
            intent: {split: class_split_counts[intent].get(split, 0) for split in EXPECTED_SPLITS}
            for intent in EXPECTED_INTENTS
        },
        "style_counts": {style: style_counts.get(style, 0) for style in EXPECTED_STYLES},
        "class_style_counts": {
            intent: {style: class_style_counts[intent].get(style, 0) for style in EXPECTED_STYLES}
            for intent in EXPECTED_INTENTS
        },
        "out_of_context_split": {
            split: out_of_context_split.get(split, 0) for split in EXPECTED_SPLITS
        },
        "max_class_ratio": round(ratio, 4),
        "class_ratio_within_limit": ratio <= MAX_CLASS_RATIO,
        "group_cross_split_leakage": len(leaked_groups),
        "classes_missing_a_style": missing_style_classes,
        "errors": errors,
    }
    return errors, summary


def _format_distribution(summary: dict[str, Any]) -> str:
    lines = [
        "| Intent | Contoh | Porsi | few_shot | val | test | Grup |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    total = summary["total_examples"]
    groups_by_intent = summary.get("group_counts_by_intent", {})
    for intent in EXPECTED_INTENTS:
        count = summary["class_counts"][intent]
        splits = summary["class_split_counts"][intent]
        share = 100 * count / total if total else 0
        lines.append(
            f"| `{intent}` | {count} | {share:.1f}% | {splits['few_shot']} | "
            f"{splits['val']} | {splits['test']} | {groups_by_intent[intent]} |"
        )
    lines.append(
        f"| **Total** | **{total}** | **100%** | **{summary['split_counts']['few_shot']}** | "
        f"**{summary['split_counts']['val']}** | **{summary['split_counts']['test']}** | "
        f"**{summary['total_groups']}** |"
    )
    return "\n".join(lines)


def _format_styles(summary: dict[str, Any]) -> str:
    lines = ["| Intent | formal | santai | slang | typo |", "|---|---:|---:|---:|---:|"]
    for intent in EXPECTED_INTENTS:
        counts = summary["class_style_counts"][intent]
        lines.append(
            f"| `{intent}` | {counts['formal']} | {counts['santai']} | "
            f"{counts['slang']} | {counts['typo']} |"
        )
    total = summary["style_counts"]
    lines.append(
        f"| **Total** | **{total['formal']}** | **{total['santai']}** | "
        f"**{total['slang']}** | **{total['typo']}** |"
    )
    return "\n".join(lines)


def groups_per_intent(payload: dict[str, Any]) -> Counter[str]:
    groups: dict[str, set[str]] = defaultdict(set)
    for example in payload.get("examples", []):
        groups[str(example["intent"])].add(str(example["template_group_id"]))
    return Counter({intent: len(values) for intent, values in groups.items()})


def render_card(payload: dict[str, Any], summary: dict[str, Any]) -> str:
    groups = groups_per_intent(payload)
    group_rows = "\n".join(
        f"| `{intent}` | {groups.get(intent, 0)} |" for intent in EXPECTED_INTENTS
    )
    distribution = _format_distribution(summary)
    styles = _format_styles(summary)
    oot = summary["out_of_context_split"]

    return f"""# Dataset Card: Intent Klasifikasi Kost Umik Susi

Status: **dummy terkurasi**. Dataset ini bukan data produksi dan belum
diverifikasi oleh penghuni atau pengelola. Ganti dengan dataset dari PIC tanpa
mengubah kode validasi.

| Item | Nilai |
|---|---|
| File | `data/dummy/intent_examples.json` |
| Versi dataset | `{payload.get('version')}` |
| Tanggal update | `{payload.get('updated_at')}` |
| Jumlah contoh | **{summary['total_examples']}** |
| Jumlah kelas | **{len(EXPECTED_INTENTS)}** |
| Jumlah template group | **{summary['total_groups']}** |
| Rasio kelas | **{summary['max_class_ratio']:.2f} : 1** (batas 1 : 1.5) |
| Kebocoran grup antar-split | **{summary['group_cross_split_leakage']}** |
| Validator | `python3 -m ai.src.intent.dataset` |

## 1. Tujuan dan penggunaan

Dataset dipakai untuk merancang prompt few-shot, memilih contoh retrieval,
mengukur klasifikasi intent, dan menguji routing chatbot. Dataset **bukan**
sumber fakta harga, fasilitas, atau status kamar. Fakta hanya berasal dari
corpus RAG UMKM.

## 2. Taksonomi 8 kelas dan batas kelas

| Intent | Definisi | Contoh pemicu | Bukan kelas ini |
|---|---|---|---|
| `tanya_harga` | Biaya sewa, deposit, listrik, air, admin, pembayaran, nego. | "Berapa sewa per bulan?", "Depositnya berapa?" | Status kamar, aturan tamu. |
| `tanya_fasilitas` | Fasilitas kamar atau bersama. | "Ada AC?", "WiFi kencang?" | Aturan memakai dapur. |
| `tanya_ketersediaan` | Ketersediaan, status kamar, booking, survei. | "Kamar B2 kosong?", "Cara booking?" | Harga kamar. |
| `tanya_lokasi` | Alamat, peta, jarak, akses, lingkungan. | "Dekat UBAYA?", "Alamatnya di mana?" | Aturan kos. |
| `tanya_aturan` | Aturan tamu, jam malam, masak, hewan, gender, minimal sewa. | "Boleh bawa tamu?", "Jam malam?" | Harga deposit. |
| `keluhan` | Laporan kerusakan atau gangguan yang sudah terjadi. | "AC rusak", "WiFi lambat". | Pertanyaan apakah ada AC. |
| `sapaan_umum` | Sapaan, pembuka, terima kasih, penutup. | "Halo", "Makasih infonya". | Pertanyaan faktual. |
| `di_luar_konteks` | Topik di luar kos. | Resep, cuaca, politik, coding, kesehatan. | Pertanyaan tentang kos. |

Aturan batas yang dipakai:

1. Pertanyaan biaya selalu `tanya_harga`, termasuk deposit dan listrik.
2. Pertanyaan ketersediaan fisik atau proses sewa selalu
   `tanya_ketersediaan`, termasuk booking dan survei.
3. Kalimat yang menyatakan masalah yang sedang dialami selalu `keluhan`,
   bukan `tanya_fasilitas`.
4. Sapaan yang langsung diikuti pertanyaan faktual diberi label sesuai
   pertanyaan faktualnya. Sapaan murni tetap `sapaan_umum`.
5. Topik umum yang tidak bisa dijawab dari corpus UMKM diberi label
   `di_luar_konteks`.

## 3. Distribusi kelas aktual

{distribution}

Jumlah template group per kelas:

| Intent | Grup |
|---|---:|
{group_rows}

Rasio kelas dihitung dari kelas terbesar dibagi kelas terkecil. Nilai aktual
**{summary['max_class_ratio']:.2f} : 1**, di bawah batas **1 : 1.5**. Kelas
`di_luar_konteks` sengaja lebih besar karena dipakai untuk uji refusal dan
guardrail.

## 4. Distribusi split aktual

| Split | Contoh | Porsi |
|---|---:|---:|
| `few_shot` | {summary['split_counts']['few_shot']} | {100 * summary['split_counts']['few_shot'] / summary['total_examples']:.1f}% |
| `val` | {summary['split_counts']['val']} | {100 * summary['split_counts']['val'] / summary['total_examples']:.1f}% |
| `test` | {summary['split_counts']['test']} | {100 * summary['split_counts']['test'] / summary['total_examples']:.1f}% |

Kelas `di_luar_konteks` pada split test: **{oot['test']} contoh** (syarat
minimal 15). Sebaran lengkap: few_shot {oot['few_shot']}, val {oot['val']},
test {oot['test']}.

## 5. Distribusi gaya bahasa aktual

{styles}

Gaya `typo` meniru salah ketik yang wajar, bukan merusak kata kunci utama.
Gaya `slang` memakai bentuk percakapan seperti "gak", "brp", "dong". Gaya
`formal` memakai kalimat lengkap. Gaya `santai` berada di antara formal dan
slang.

## 6. Protokol split anti-leakage

1. Unit split adalah `template_group_id`, bukan baris.
2. Semua parafrasa dalam satu grup wajib berada pada split yang sama.
3. Grup dipilih ke `few_shot`, `val`, atau `test` sebelum contoh ditulis.
4. Validator menghitung irisan grup antar-split dan gagal jika ada satu saja.
5. Rasio kelas dijaga saat memilih grup: setiap kelas punya minimal satu grup
   di `few_shot`, `val`, dan `test`, kecuali `di_luar_konteks` yang punya
   porsi test lebih besar.
6. Teks duplikat persis ditolak agar tidak ada kebocoran lewat salinan.

Hasil validasi saat ini: **{summary['group_cross_split_leakage']} grup bocor**
dan **{len(set(summary['errors']))} error**.

## 7. Penanganan keseimbangan kelas

1. Kurasi grup dilakukan per kelas, bukan menambah baris acak.
2. Setiap kelas memiliki {min(summary['class_counts'].values())} sampai
   {max(summary['class_counts'].values())} contoh.
3. Rasio maksimal 1 : 1.5 dicek otomatis oleh validator.
4. Saat training atau pemilihan few-shot, gunakan sampling stratifikasi per
   kelas dan laporkan macro-F1, bukan accuracy saja.
5. Kelas `di_luar_konteks` diprioritaskan pada test untuk mengukur refusal.

## 8. Keterbatasan

1. Seluruh contoh adalah dummy buatan tim, bukan pertanyaan nyata calon
   penghuni.
2. Distribusi topik belum mewakili semua kecamatan atau semua tipe pencari
   kos.
3. Gaya `typo` tidak mencakup semua pola salah ketik, misalnya penyingkatan
   ekstrem atau campuran bahasa daerah.
4. Label `sapaan_umum` dan pertanyaan singkat dapat tumpang tindih secara
   semantik. Aturan prioritas pada bagian 2 dipakai untuk menjaganya.
5. Dataset ini tidak boleh dipakai untuk mengevaluasi kebenaran fakta. Untuk
   itu gunakan corpus RAG dan test set retrieval.

## 9. Reproduksi

```bash
python3 -m ai.src.intent.dataset
```

Validator menulis ulang dataset card ini dan ringkasan mesin di
`reports/intent_dataset_summary.json`.
"""


def run(
    path: Path,
    card_path: Path = DEFAULT_CARD_PATH,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
    write_card: bool = True,
) -> tuple[bool, dict[str, Any]]:
    payload = load_dataset(path)
    errors, summary = validate(payload)
    summary["dataset_path"] = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
    summary["group_counts_by_intent"] = dict(groups_per_intent(payload))
    summary["valid"] = not errors

    if errors:
        print(json.dumps({"valid": False, "errors": errors}, indent=2, ensure_ascii=False))
        return False, summary

    if write_card:
        card_path.parent.mkdir(parents=True, exist_ok=True)
        card_path.write_text(render_card(payload, summary), encoding="utf-8")
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    printable = {
        "valid": True,
        "total_examples": summary["total_examples"],
        "classes": len(EXPECTED_INTENTS),
        "class_counts": summary["class_counts"],
        "split_counts": summary["split_counts"],
        "out_of_context_split": summary["out_of_context_split"],
        "max_class_ratio": summary["max_class_ratio"],
        "groups": summary["total_groups"],
        "group_cross_split_leakage": summary["group_cross_split_leakage"],
        "card": str(card_path.relative_to(ROOT)),
        "classes_missing_a_style": summary["classes_missing_a_style"],
    }
    print(json.dumps(printable, indent=2, ensure_ascii=False))
    return True, summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", type=Path, default=None)
    parser.add_argument("--card", type=Path, default=DEFAULT_CARD_PATH)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY_PATH)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()

    path = args.path or load_settings().intent_examples_path
    ok, _ = run(path, args.card, args.summary, write_card=not args.check_only)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
