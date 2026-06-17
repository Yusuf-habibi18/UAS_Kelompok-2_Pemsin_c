from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

# ── Import persis dari UAS.ipynb Cell 0 ──────────────────────────────────
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

app = Flask(__name__)
CORS(app)

# ══════════════════════════════════════════════════════════════════════════
# CELL 1 — Memuat & Preprocessing Dataset
# ══════════════════════════════════════════════════════════════════════════
print("========= MENGEKREK & MEMPROSES DATASET =========")

df_meta = pd.read_csv("country_metadata.csv")
df_tax  = pd.read_csv("government_expenditure.csv")

df_meta = df_meta[df_meta['income_group'] != 'Not classified']
df_meta = df_meta.dropna(subset=['income_group', 'region'])

df_tax.columns = ['country_name', 'country_code', 'year', 'tax_share']

df_merged = pd.merge(
    df_tax,
    df_meta[['country_code', 'region', 'income_group']],
    on='country_code', how='inner'
)

# ══════════════════════════════════════════════════════════════════════════
# CELL 2 — Feature Engineering & Split
# ══════════════════════════════════════════════════════════════════════════
print(f"Total baris data gabungan yang siap dilatih: {len(df_merged)} baris.\n")

le_region = LabelEncoder()
df_merged['region_encoded'] = le_region.fit_transform(df_merged['region'])

X = df_merged[['year', 'tax_share', 'region_encoded']]
y = df_merged['income_group']

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# ══════════════════════════════════════════════════════════════════════════
# CELL 3 — Training Model
# ══════════════════════════════════════════════════════════════════════════
print("========= PROSES TRAINING ALGORITMA DECISION TREE =========")

model_dt = DecisionTreeClassifier(criterion='entropy', max_depth=4, random_state=42)
model_dt.fit(X_train, y_train)

# ══════════════════════════════════════════════════════════════════════════
# CELL 4 — Evaluasi Model
# ══════════════════════════════════════════════════════════════════════════
print("🌳 Model Decision Tree berhasil dilatih!\n")
print("========= EVALUASI PERFORMA MODEL (UNTUK BAB IV LAPORAN) =========")

y_pred   = model_dt.predict(X_test)
akurasi  = accuracy_score(y_test, y_pred)
print(f"🎯 Nilai Akurasi Model: {akurasi * 100:.2f}%\n")

print("📊 Laporan Klasifikasi Lengkap (Classification Report):")
report_str = classification_report(y_test, y_pred)
print(report_str)
report_dict = classification_report(y_test, y_pred, output_dict=True)

fitur_names = ['Year', 'Tax Share', 'Region Encoded']
tree_rules  = export_text(model_dt, feature_names=fitur_names)
print("\n📋 Aturan Struktur Pohon Keputusan (Decision Rules Tekstual):")
print(tree_rules)

print("\n📍 Mapping Indeks Angka untuk Fitur Wilayah (Region):")
region_map = {}
for index, label in enumerate(le_region.classes_):
    print(f"   Indeks {index} = {label}")
    region_map[label] = int(index)

# ── Data tambahan untuk API ────────────────────────────────────────────────
cm          = confusion_matrix(y_test, y_pred, labels=model_dt.classes_).tolist()
income_dist = df_merged['income_group'].value_counts().to_dict()
region_dist = df_merged['region'].value_counts().to_dict()

per_class = {}
for cls in model_dt.classes_:
    r = report_dict.get(cls, {})
    per_class[cls] = {
        'precision': round(r.get('precision', 0) * 100, 1),
        'recall':    round(r.get('recall',    0) * 100, 1),
        'f1':        round(r.get('f1-score',  0) * 100, 1),
        'support':   int(r.get('support', 0)),
    }

feature_importance = {
    'Year':           round(float(model_dt.feature_importances_[0]) * 100, 1),
    'Tax Share':      round(float(model_dt.feature_importances_[1]) * 100, 1),
    'Region Encoded': round(float(model_dt.feature_importances_[2]) * 100, 1),
}

# ══════════════════════════════════════════════════════════════════════════
# CELL 5 — Simpan visualisasi pohon (opsional, untuk screenshot laporan)
# ══════════════════════════════════════════════════════════════════════════
try:
    plt.figure(figsize=(24, 12), dpi=300)
    plot_tree(
        model_dt,
        feature_names=['Tahun (Year)', 'Tax Share (%)', 'Wilayah (Region Encoded)'],
        class_names=list(model_dt.classes_),
        filled=True,
        rounded=True,
        fontsize=10,
        precision=2
    )
    plt.title(
        "Diagram Percabangan Pohon Keputusan Klasifikasi Kelas Pendapatan Negara",
        fontsize=16, fontweight='bold', pad=20
    )
    plt.savefig("static/pohon_keputusan_fiskal_hd.png", bbox_inches='tight')
    plt.close()
    print("✅ Gambar pohon disimpan ke static/pohon_keputusan_fiskal_hd.png")
except Exception as e:
    print(f"⚠ Gambar pohon tidak disimpan: {e}")


# ══════════════════════════════════════════════════════════════════════════
# FLASK ROUTES
# ══════════════════════════════════════════════════════════════════════════
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/stats')
def stats():
    return jsonify({
        'dataset': {
            'total_rows':      len(df_merged),
            'total_countries': int(df_merged['country_code'].nunique()),
            'year_min':        int(df_merged['year'].min()),
            'year_max':        int(df_merged['year'].max()),
            'income_dist':     income_dist,
            'region_dist':     region_dist,
        },
        'model': {
            'akurasi':            round(akurasi * 100, 2),
            'classes':            list(model_dt.classes_),
            'confusion_matrix':   cm,
            'per_class':          per_class,
            'feature_importance': feature_importance,
            'tree_rules':         tree_rules,
        },
        'region_map':  region_map,
        'train_size':  len(X_train),
        'test_size':   len(X_test),
    })


@app.route('/api/predict', methods=['POST'])
def predict():
    body = request.get_json()
    try:
        year       = float(body['year'])
        tax_share  = float(body['tax_share'])
        region_str = str(body['region'])
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({'error': f'Input tidak valid: {e}'}), 400

    if region_str not in le_region.classes_:
        return jsonify({'error': f'Region tidak dikenal: {region_str}'}), 400

    region_enc = int(le_region.transform([region_str])[0])
    fitur      = np.array([[year, tax_share, region_enc]])
    hasil      = model_dt.predict(fitur)[0]
    proba      = model_dt.predict_proba(fitur)[0]
    proba_dict = {c: round(float(p) * 100, 1) for c, p in zip(model_dt.classes_, proba)}

    return jsonify({
        'prediksi':       hasil,
        'probabilitas':   proba_dict,
        'region_encoded': region_enc,
    })


if __name__ == '__main__':
    print("=" * 55)
    print(f"  🎯 Akurasi model : {akurasi * 100:.2f}%")
    print(f"  📦 Total data    : {len(df_merged)} baris")
    print(f"  🌍 Total negara  : {df_merged['country_code'].nunique()}")
    print(f"  🚀 Server        : http://127.0.0.1:5000")
    print("=" * 55)
    app.run(debug=True)