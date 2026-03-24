# visualizaciones_tipsplit.py


import json
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


# =========================
# CONFIG
# =========================
# Cambia esta ruta si tu JSON está en otro lugar:
JSON_PATH = Path("tipsplit_historial.json")

# Si estás en el entorno donde el archivo está montado (como el que me compartiste), usa:
# JSON_PATH = Path("/mnt/data/tipsplit_historial.json")


# =========================
# CARGA + LIMPIEZA
# =========================
def load_data(json_path: Path) -> pd.DataFrame:
    if not json_path.exists():
        raise FileNotFoundError(
            f"No encontré el archivo en: {json_path}\n"
            f"- Verifica la ruta JSON_PATH\n"
            f"- O mueve el archivo al mismo folder que este script"
        )

    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list) or len(data) == 0:
        raise ValueError("El JSON no contiene una lista de registros válida o está vacío.")

    df = pd.DataFrame(data)

    # Asegurar columnas mínimas
    required = [
        "timestamp", "pais", "moneda",
        "total_cuenta", "propina", "total_con_propina",
        "tip_pct", "modo", "n_personas"
    ]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas esperadas en el JSON: {missing}")

    # Parse timestamp
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")

    # Convertir a numérico por si vienen como strings
    for col in ["total_cuenta", "propina", "total_con_propina", "tip_pct", "n_personas"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Quitar filas claramente inválidas
    df = df.dropna(subset=["pais", "total_cuenta", "tip_pct", "n_personas"])

    return df


# =========================
# 1) PRECIOS POR PAÍS
# =========================
def plot_precios_por_pais(df: pd.DataFrame) -> None:
    # OJO: estás mezclando monedas (MXN/USD/EUR). Para evitar conclusiones malas,
    # lo graficamos por país *y moneda* usando la mediana del total_cuenta.
    g = (
        df.groupby(["pais", "moneda"], as_index=False)
        .agg(
            n_registros=("total_cuenta", "count"),
            mediana_total_cuenta=("total_cuenta", "median"),
            promedio_total_cuenta=("total_cuenta", "mean"),
        )
        .sort_values(["pais", "moneda"])
    )

    labels = [f"{r.pais} ({r.moneda})" for r in g.itertuples(index=False)]
    values = g["mediana_total_cuenta"].tolist()

    plt.figure()
    plt.bar(labels, values)
    plt.title("Mediana de total_cuenta por país (separado por moneda)")
    plt.xlabel("País (Moneda)")
    plt.ylabel("Mediana total_cuenta")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.show()


# =========================
# 2) CANTIDAD DE GENTE
# =========================
def plot_cantidad_de_gente(df: pd.DataFrame) -> None:
    # Histograma de n_personas
    # (cuántas veces aparece cada número de personas)
    counts = (
        df["n_personas"]
        .round()
        .astype(int)
        .value_counts()
        .sort_index()
    )

    plt.figure()
    plt.bar(counts.index.astype(str), counts.values)
    plt.title("Distribución de n_personas")
    plt.xlabel("Número de personas")
    plt.ylabel("Número de registros")
    plt.tight_layout()
    plt.show()


# =========================
# 3) PORCENTAJES DE PROPINA
# =========================
def plot_porcentajes_propina(df: pd.DataFrame) -> None:
    # Mostrar tip_pct como porcentaje (0.12 -> 12)
    tip_pct_percent = (df["tip_pct"] * 100).round(2)

    # Distribución (histograma) de porcentajes
    plt.figure()
    plt.hist(tip_pct_percent.dropna(), bins=10)
    plt.title("Distribución de porcentajes de propina (tip_pct)")
    plt.xlabel("Propina (%)")
    plt.ylabel("Frecuencia")
    plt.tight_layout()
    plt.show()


# =========================
# MAIN
# =========================
def main():
    df = load_data(JSON_PATH)

    # (Opcional) imprime un mini resumen para verificar que cargó bien
    print("Registros cargados:", len(df))
    print("Países:", sorted(df["pais"].dropna().unique().tolist()))
    print("Monedas:", sorted(df["moneda"].dropna().unique().tolist()))
    print("tip_pct únicos:", sorted(df["tip_pct"].dropna().unique().tolist()))
    print("n_personas únicos:", sorted(df["n_personas"].dropna().unique().tolist()))

    plot_precios_por_pais(df)
    plot_cantidad_de_gente(df)
    plot_porcentajes_propina(df)


if __name__ == "__main__":
    main()