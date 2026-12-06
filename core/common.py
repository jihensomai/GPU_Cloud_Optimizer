"""Outils partagés : horizon temporel, pools de GPU, durées effectives."""
import math

import pandas as pd


def horizon(d):
    g = d["params"]["general"]
    hs = int(g["heures_par_slot"])
    nb = int(g["nb_jours"]) * 24 // hs
    return nb, hs, 24 // hs


def slot_label(d, t):
    nb, hs, spd = horizon(d)
    jours = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    return f"{jours[(t // spd) % 7]} {(t % spd) * hs:02d}h"


def jobs_enrichis(d, scen):
    """Jobs + projet + équipe + besoins en heures A100-équivalent."""
    j = d["jobs"].merge(d["projets"][["id", "equipe", "valeur", "deadline_jour", "donnees_sensibles"]],
                        left_on="projet", right_on="id", suffixes=("", "_p")).drop(columns="id_p")
    j["duree_h_A100"] = j["duree_h_A100"] * scen.get("mult_duree", 1.0)
    j["heures_A100eq"] = j["nb_gpu"] * j["duree_h_A100"]
    j["predecesseur"] = j["predecesseur"].fillna("")
    return j


def duree_slots(d, job, gpu):
    _, hs, _ = horizon(d)
    return max(1, math.ceil(job["duree_h_A100"] / gpu["vitesse_A100eq"] / hs))


def pools_table(r1):
    return r1["pools"].set_index("pool")
