import pulp as pl
import pandas as pd


def resolver_pmp(datos: dict) -> dict:
    P = datos["productos"]
    L = datos["lineas"]
    T = datos["periodos"]
    demanda = datos["demanda"]

    horas_brutas = datos["dias_semana"] * datos["turnos_dia"] * datos["horas_turno"]
    horas_efectivas = {l: max(0.0, horas_brutas - float(datos["paradas_h"][l])) for l in L}
    K_min = {l: horas_efectivas[l] * 60.0 for l in L}

    costo_act = datos["costo_activacion"]
    tiempo = datos["tiempo_min"]
    costo = datos["costo_prod"]
    inv0 = datos["inv_inicial_pt"]
    h = datos["costo_inv_pt"]
    SS = datos["inv_seguridad_pt"]
    lote_p = datos["lote_pt"]
    W = float(datos["cap_almacen_pt"])

    A = [
        (p, l)
        for p in P
        for l in L
        if l in tiempo.get(p, {}) and l in costo.get(p, {}) and tiempo[p][l] is not None
    ]

    m = pl.LpProblem("PMP_MOBILTEC", pl.LpMinimize)

    n = {
        (p, l, t): pl.LpVariable(f"n_{p}_{l}_{t}", lowBound=0, cat="Integer")
        for (p, l) in A
        for t in T
    }
    y = {
        (l, t): pl.LpVariable(f"y_{l}_{t}", cat="Binary")
        for l in L
        for t in T
    }
    I = {
        (p, t): pl.LpVariable(f"I_{p}_{t}", lowBound=float(SS[p]), cat="Continuous")
        for p in P
        for t in T
    }

    m += (
        pl.lpSum(float(costo[p][l]) * float(lote_p[p]) * n[p, l, t] for (p, l) in A for t in T)
        + pl.lpSum(float(h[p]) * I[p, t] for p in P for t in T)
        + pl.lpSum(float(costo_act[l]) * y[l, t] for l in L for t in T),
        "Costo_Total_PMP",
    )

    for p in P:
        for idx_t, t in enumerate(T):
            previo = float(inv0[p]) if idx_t == 0 else I[p, T[idx_t - 1]]
            prod_t = pl.lpSum(
                float(lote_p[p]) * n[p, l, t] for l in L if (p, l) in A
            )
            m += (
                I[p, t] == previo + prod_t - float(demanda[p][idx_t]),
                f"bal_{p}_{t}",
            )

    for idx_t, t in enumerate(T):
        m += pl.lpSum(I[p, t] for p in P) <= W, f"alm_{t}"

        for l in L:
            m += (
                pl.lpSum(
                    float(tiempo[p][l]) * float(lote_p[p]) * n[p, l, t]
                    for p in P
                    if (p, l) in A
                )
                <= K_min[l] * y[l, t],
                f"cap_{l}_{t}",
            )

    estado_codigo = m.solve(pl.PULP_CBC_CMD(msg=False, gapRel=0.0))
    estado = pl.LpStatus[estado_codigo]

    if estado != "Optimal":
        return {
            "factible": False,
            "estado": estado,
            "mensaje": (
                f"El modelo PMP no encontro solucion optima/factible (Estado: {estado}). "
                "Revisa demanda, capacidad efectiva de lineas, inventario de seguridad o almacenamiento."
            ),
        }

    val_int = lambda v: int(round(pl.value(v) or 0.0))
    val_float = lambda v: float(pl.value(v) or 0.0)

    filas_prod = []
    for (p, l) in A:
        for t in T:
            lotes_val = val_int(n[p, l, t])
            uds_val = lotes_val * int(lote_p[p])
            hrs_val = (float(tiempo[p][l]) * uds_val) / 60.0
            costo_val = float(costo[p][l]) * uds_val
            filas_prod.append({
                "Producto": p,
                "Linea": l,
                "Periodo": t,
                "Semana": f"S{t}",
                "Lotes": lotes_val,
                "Unidades": uds_val,
                "Horas": round(hrs_val, 2),
                "Costo_Prod": round(costo_val, 2),
            })

    df_prod = pd.DataFrame(filas_prod)

    prod_total_pt = {
        p: [
            int(df_prod[(df_prod["Producto"] == p) & (df_prod["Periodo"] == t)]["Unidades"].sum())
            for t in T
        ]
        for p in P
    }

    filas_inv = []
    for t in T:
        inv_sem_total = sum(val_float(I[p, t]) for p in P)
        for p in P:
            filas_inv.append({
                "Elemento": p,
                "Tipo": "Producto terminado",
                "Periodo": t,
                "Semana": f"S{t}",
                "Inv_Final": round(val_float(I[p, t]), 2),
                "Costo_Inv": round(float(h[p]) * val_float(I[p, t]), 2),
                "Almacen_Total_Sem": round(inv_sem_total, 2),
            })
    df_inv = pd.DataFrame(filas_inv)

    filas_lineas = []
    for l in L:
        for t in T:
            hrs_usadas = (
                sum(
                    float(tiempo[p][l]) * float(lote_p[p]) * val_int(n[p, l, t])
                    for p in P
                    if (p, l) in A
                )
                / 60.0
            )
            cap_h = horas_efectivas[l]
            util_pct = (100.0 * hrs_usadas / cap_h) if cap_h > 0 else 0.0
            act_val = val_int(y[l, t])
            filas_lineas.append({
                "Linea": l,
                "Periodo": t,
                "Semana": f"S{t}",
                "Activada": act_val,
                "Horas_Usadas": round(hrs_usadas, 2),
                "Capacidad_H": round(cap_h, 2),
                "Utilizacion_Pct": round(util_pct, 1),
                "Costo_Act": round(float(costo_act[l]) * act_val, 2),
            })
    df_lineas = pd.DataFrame(filas_lineas)

    c_prod = sum(
        float(costo[p][l]) * float(lote_p[p]) * val_int(n[p, l, t])
        for (p, l) in A
        for t in T
    )
    c_inv = sum(float(h[p]) * val_float(I[p, t]) for p in P for t in T)
    c_act = sum(float(costo_act[l]) * val_int(y[l, t]) for l in L for t in T)
    c_total = float(pl.value(m.objective) or (c_prod + c_inv + c_act))

    df_costos = pd.DataFrame({
        "Concepto": ["Produccion", "Inventario PT", "Activacion de lineas", "Total PMP"],
        "Costo": [round(c_prod, 2), round(c_inv, 2), round(c_act, 2), round(c_total, 2)],
    })

    return {
        "factible": True,
        "estado": estado,
        "df_prod": df_prod,
        "df_inv": df_inv,
        "df_lineas": df_lineas,
        "df_costos": df_costos,
        "prod_total_pt": prod_total_pt,
        "costo_prod": round(c_prod, 2),
        "costo_inv_pt": round(c_inv, 2),
        "costo_act": round(c_act, 2),
        "costo_total_pmp": round(c_total, 2),
    }