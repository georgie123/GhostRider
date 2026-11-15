"""Qualification commune des indices et fusion sans perte de catégorie."""

CATEGORIE_LIGNE_LONGUE = 'LIGNE LONGUE — À VÉRIFIER'


def priorite_categorie(categorie):
    return {'BACKDOOR': 0, 'SPAM SEO': 1, 'CHAINE SUSPECTE': 2}.get(categorie, 3)


def fusionner_alertes(resultats, index_categorie=3):
    """Grouper par ligne ET catégorie, dans le format de tuple du moteur."""
    index_motif = 1 if index_categorie == 3 else 2
    groupes = {}
    for resultat in resultats:
        cle = (resultat[0], resultat[index_categorie])
        entree, motifs = groupes.setdefault(cle, (list(resultat), []))
        if resultat[index_motif] not in motifs:
            motifs.append(resultat[index_motif])
        entree[index_motif] = ', '.join(motifs)
    return [tuple(e) for e, _ in sorted(
        groupes.values(), key=lambda g: (g[0][0], priorite_categorie(g[0][index_categorie])))]
