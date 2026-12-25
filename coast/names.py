"""Everything on the chart that was decided by hand. Positions are in terrain cells (640 x 440)."""

# text, x, y, style, anchor (l, m, r), angle. "/" starts a new line.
NAMES = [
    ("MER DE MINUIT", 165, 352, "sea", "m", 8),
    ("BAIE DE LA VEILLÉE", 288, 119, "bay", "m", -6),
    ("Baie des Berceuses", 508, 421, "water", "m", 0),
    ("Chenal de l'Insomnie", 349, 224, "water", "m", 78),
    ("Grève/aux Algues", 371, 252, "small", "m", 0),
    ("Plateau des Chuchotements", 172, 66, "small", "m", 0),
    ("Banc des/Longues Nuits", 60, 207, "small", "m", 0),
    ("Basse Perdue", 77, 326, "small", "m", 0),
    ("L'Édredon", 28, 128, "small", "m", 0),
    ("Rivière de Veillée", 467, 176, "small", "m", 0),
    ("Rivière de Minuit", 449, 230, "small", "l", 0),
    ("Rivière des Songes", 440, 82, "small", "l", 0),
    ("Rivière Blanche", 513, 327, "small", "m", 0),
    ("Anse de la Bougie", 460, 112, "small", "l", 0),
    ("Anse du Somnambule", 399, 304, "small", "l", 0),
    ("Étang des Étoiles", 603, 342, "small", "r", 0),
    ("Les Miettes", 539, 398, "small", "r", 0),
    ("ÎLE DU LOIR", 287, 190, "island", "m", 0),
    ("Île aux/Cloches", 248, 58, "land", "m", 0),
    ("Île aux/Fougères", 573, 413, "cape", "m", 0),
    ("Île Bougie", 474, 383, "cape", "r", 0),
    ("Les Deux/Dormeuses", 294, 268, "cape", "r", 0),
    ("Les Oreillers", 350, 297, "cape", "r", 0),
    ("Le Chat", 204, 172, "cape", "r", 0),
    ("Pointe du Renard", 410, 404, "renard", "r", 0),
    ("Pointe de la/Dernière Heure", 211, 199, "cape", "r", 0),
    ("Bec de l'Aube", 311, 150, "cape", "m", 0),
    ("Pointe Muette", 249, 252, "cape", "m", 0),
    ("Pointe du Sonneur", 287, 52, "cape", "l", 0),
    ("Pointe du Veilleur", 365, 92, "cape", "r", 0),
    ("Pointe des Bâillements", 404, 131, "cape", "m", 0),
    ("Roche Tiède", 420, 141, "cape", "r", 0),
    ("Pointe des Adieux", 393, 190, "cape", "r", 0),
    ("LES MONTS SOURDS", 562, 76, "hills", "m", 0),
    ("Signal de Quatre-Heures", 511, 265, "cape", "m", 0),
    ("La Lanterne", 452, 320, "cape", "m", 0),
    ("Dunes aux Ombelles", 594, 373, "small", "m", 0),
]
# name, x, y, houses, label dx, dy, anchor, church
TOWNS = [
    ("VEILLÉE", 489, 156, 26, -2, -15, "m", True),
    ("Port-Traversin", 265, 214, 12, 0, -6, "m", True),
    ("Port-Édredon", 401, 262, 16, 8, 0, "l", True),
    ("Port-Plume", 438, 344, 9, 0, -6, "m", False),
    ("Saint-Loir", 445, 63, 10, 7, 0, "l", True),
    ("Les Ombelles", 584, 362, 8, 6, -3, "l", False),
    ("Quatre-Heures", 460, 243, 7, 6, 2, "l", False),
]
# x, y, text, label side
LIGHTS = [
    (419, 389, "Fl(4)15s 58m 24M", "r"),
    (225, 211, "Fl.5s 41m 22M", "l"),
    (312, 160, "Oc(2)6s 27m 12M", "r"),
    (279, 41, "Iso.4s 19m 10M/(cloche)", "l"),
    (443, 151, "Dir.Q.WRG 14m 9M", "R"),
    (320, 278, "Fl.G.10s 13m 6M/(discret)", "r"),
    (372, 95, "Fl(2)R.6s 21m 8M", "l"),
    (505, 160, "F.Or 9m 3M (1)", "r"),
]
# x, y, kind: R port, G starboard, N/S/E/W cardinal
BUOYS = [(424, 150, "G"), (433, 146, "R"), (455, 160, "G"), (166, 222, "W"), (346, 262, "E"), (283, 62, "S"), (486, 408, "S"), (398, 82, "G")]
WRECKS = [(150, 128, "La Bonne Nuit (1843)"), (232, 300, "Morphée")]
SUMMITS = [(534, 8, 143), (551, 57, 109), (569, 93, 111), (463, 189, 43), (304, 200, 32), (511, 258, 96), (449, 327, 64)]

TITLE = [  # text, size, font, colour
    ("CÔTE DE LA VEILLÉE", 47, "C059-Bold", "ink"),
    ("de la Pointe du Renard à l'Île aux Cloches", 27, "C059-Italic", "ink"),
    ("", 10, "C059-Roman", "ink"),
    ("Levé exécuté dans la nuit du 24 décembre 2026", 21, "C059-Roman", "ink"),
    ("Sondes en mètres, rapportées au zéro des cartes", 21, "C059-Roman", "ink"),
    ("Longitudes comptées à partir du méridien du Renard", 21, "C059-Roman", "ink"),
    ("", 10, "C059-Roman", "ink"),
    ("CÔTE IMAGINAIRE", 21, "NimbusSans-Bold", "magenta"),
    ("NE PAS UTILISER POUR LA NAVIGATION", 21, "NimbusSans-Bold", "magenta"),
]
NOTE = [
    ("(1) FENÊTRE DE VEILLÉE", 20, "NimbusSans-Bold", "magenta"),
    ("Lumière fixe, visible toute la nuit à l'entrée du bourg.", 20, "C059-Italic", "ink"),
    ("Elle ne figure pas au Livre des feux,", 20, "C059-Italic", "ink"),
    ("mais on peut compter dessus.", 20, "C059-Italic", "ink"),
]
