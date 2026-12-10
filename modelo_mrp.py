import pulp as pl
import pandas as pd


def resolver_mrp(datos: dict, resultado_pmp: dict) -> dict:
    if not resultado_pmp or not resultado_pmp.get("factible"):
        return {
            "factible": False,
            "estado": "Not Solved",
            "mensaje": "No se puede ejecutar el MRP porque el PMP no tiene una solucion factible.",
        }

    T = datos["periodos"]
    n_periodos = len(T)
    PT = datos["productos"]
    COMP = datos["componentes"]
    MP = datos["materias_primas"]

    elementos = PT + COMP + MP
    prod_pmp = resultado_pmp["prod_total_pt"]

    inv0 = {}
    for p in PT:
        inv0[p] = float(datos["inv_inicial_pt"].get(p, 0.0))
    for elem in COMP + MP:
        inv0[elem] = float(datos["inv_inicial_mat"].get(elem, 0.0))

    lote = {}
    for p in PT:
        lote[p] = max(1, int(datos["lote_pt"].get(p, 10)))
    for elem in COMP + MP:
        lote[elem] = max(1, int(datos["lote_mat"].get(elem, 1)))

    lead_time = {p: 0 for p in PT}
    for elem in COMP + MP:
        lead_time[elem] = max(0, int(datos["lead_time_mat"].get(elem, 0)))

    costo_inv = {}
    for p in PT:
        costo_inv[p] = float(datos["costo_inv_pt"].get(p, 0.0))
    for elem in COMP + MP:
        costo_inv[elem] = float(datos["costo_inv_mat"].get(elem, 0.0))

    recepciones = {}
    for p in PT:
        recepciones[p] = [0.0 for _ in T]
    for elem in COMP + MP:
        base_r = datos["recepciones_prog"].get(elem, [0.0 for _ in T])
        recepciones[elem] = [
            float(base_r[idx]) if idx < len(base_r) else 0.0
            for idx in range(n_periodos)
        ]

    bom_raw = datos.get("bom", {})
    a_ij = {
        (i, j): float(bom_raw.get(j, {}).get(i, 0.0))
        for i in elementos
        for j in elementos
    }

    m = pl.LpProblem("MRP_MOBILTEC", pl.LpMinimize)

    X = {
        (i, t): pl.LpVariable(f"X_lib_{i}_{t}", lowBound=0, cat="Continuous")
        for i in elementos
        for t in T
    }
    I = {
        (i, t): pl.LpVariable(f"I_inv_{i}_{t}", lowBound=0, cat="Continuous")
        for i in elementos
        for t in T
    }
    N = {
        (i, t): pl.LpVariable(f"N_lot_{i}_{t}", lowBound=0, cat="Integer")
        for i in elementos
        for t in T
    }

    costo_inv_comp_mp_expr = pl.lpSum(
        costo_inv[i] * I[i, t] for i in COMP + MP for t in T
    )
    costo_inv_pt_expr = pl.lpSum(
        costo_inv[p] * I[p, t] for p in PT for t in T
    )
    m += costo_inv_comp_mp_expr + costo_inv_pt_expr, "Minimizar_Costo_Inventario_MRP"

    for i in elementos:
        lt_i = lead_time[i]
        for idx_t, t in enumerate(T):
            inv_previo = inv0[i] if idx_t == 0 else I[i, T[idx_t - 1]]
            rec_prog_t = recepciones[i][idx_t]

            idx_lib = idx_t - lt_i
            llegada_t = X[i, T[idx_lib]] if idx_lib >= 0 else 0.0

            if i in PT:
                cant_pmp_t = float(prod_pmp[i][idx_t])
                m += X[i, t] == cant_pmp_t, f"fijo_pmp_{i}_{t}"
                dem_ext_t = float(datos["demanda"][i][idx_t])
            else:
                dem_ext_t = 0.0

            dem_dep_t = pl.lpSum(a_ij[(i, j)] * X[j, t] for j in elementos)

            m += (
                I[i, t] == inv_previo + rec_prog_t + llegada_t - dem_ext_t - dem_dep_t,
                f"bal_mrp_{i}_{t}",
            )

            m += X[i, t] == lote[i] * N[i, t], f"lote_mrp_{i}_{t}"

            if idx_t + lt_i >= n_periodos and lt_i > 0:
                m += X[i, t] == 0.0, f"no_llegada_fuera_horizonte_{i}_{t}"

    estado_codigo = m.solve(pl.PULP_CBC_CMD(msg=False, gapRel=0.0))
    estado = pl.LpStatus[estado_codigo]

    if estado != "Optimal":
        return {
            "factible": False,
            "estado": estado,
            "mensaje": (
                f"El modelo MRP no encontro solucion factible (Estado: {estado}). "
                "Revisa inventarios iniciales, tamanos de lote, lead times, recepciones programadas o el plan del PMP."
            ),
        }

    val_float = lambda v: float(pl.value(v) or 0.0)
    val_int = lambda v: int(round(val_float(v)))

    filas_mrp = []
    filas_compras = []

    for i in elementos:
        tipo_elem = (
            "Producto terminado"
            if i in PT
            else ("Componente interno" if i in COMP else "Materia prima")
        )
        lt_i = lead_time[i]
        for idx_t, t in enumerate(T):
            idx_lib = idx_t - lt_i
            llegada_val = val_float(X[i, T[idx_lib]]) if idx_lib >= 0 else 0.0
            dem_ext_val = float(datos["demanda"][i][idx_t]) if i in PT else 0.0
            dem_dep_val = sum(
                a_ij[(i, j)] * val_float(X[j, t]) for j in elementos
            )
            req_total_val = dem_ext_val + dem_dep_val
            rec_prog_val = recepciones[i][idx_t]
            lib_val = val_float(X[i, t])
            lotes_val = val_int(N[i, t])
            inv_final_val = val_float(I[i, t])
            costo_inv_val = costo_inv[i] * inv_final_val

            sem_recep_idx = idx_t + lt_i
            sem_recep = f"S{T[sem_recep_idx]}" if sem_recep_idx < n_periodos else "Fuera de horizonte"

            filas_mrp.append({
                "Elemento": i,
                "Tipo": tipo_elem,
                "Periodo": t,
                "Semana": f"S{t}",
                "Dem_Independiente": round(dem_ext_val, 2),
                "Dem_Dependiente": round(dem_dep_val, 2),
                "Req_Total": round(req_total_val, 2),
                "Recep_Programada": round(rec_prog_val, 2),
                "Llegada_Orden": round(llegada_val, 2),
                "Liberacion_Orden": round(lib_val, 2),
                "Lotes_Liberados": lotes_val,
                "Sem_Recepcion_Est": sem_recep,
                "Inv_Final": round(inv_final_val, 2),
                "Costo_Inv": round(costo_inv_val, 2),
            })

            if i in MP and lib_val > 0:
                filas_compras.append({
                    "Materia_Prima": i,
                    "Periodo_Emision": t,
                    "Semana_Emision": f"S{t}",
                    "Lead_Time_Sem": lt_i,
                    "Periodo_Recepcion": T[sem_recep_idx] if sem_recep_idx < n_periodos else None,
                    "Semana_Recepcion": sem_recep,
                    "Lotes": lotes_val,
                    "Cantidad_Orden": round(lib_val, 2),
                })

    df_mrp = pd.DataFrame(filas_mrp)
    df_compras = pd.DataFrame(
        filas_compras,
        columns=[
            "Materia_Prima",
            "Periodo_Emision",
            "Semana_Emision",
            "Lead_Time_Sem",
            "Periodo_Recepcion",
            "Semana_Recepcion",
            "Lotes",
            "Cantidad_Orden",
        ],
    )

    costo_inv_comp_mp = round(
        sum(
            costo_inv[i] * val_float(I[i, t])
            for i in COMP + MP
            for t in T
        ),
        2,
    )
    costo_inv_pt_mrp = round(
        sum(
            costo_inv[p] * val_float(I[p, t])
            for p in PT
            for t in T
        ),
        2,
    )

    return {
        "factible": True,
        "estado": estado,
        "df_mrp": df_mrp,
        "df_compras": df_compras,
        "costo_inv_comp_mp": costo_inv_comp_mp,
        "costo_inv_pt_mrp": costo_inv_pt_mrp,
        "costo_total_mrp": round(costo_inv_comp_mp + costo_inv_pt_mrp, 2),
    }