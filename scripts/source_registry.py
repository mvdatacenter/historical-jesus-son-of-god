"""
source_registry.py — Central registry mapping bibliography keys to download sources.

Each entry in references.bib is mapped to:
  - Ancient/Patristic: public domain URLs for downloading full text
  - Modern: instructions for obtaining copyrighted works

An entry's optional "headings" gives, per file, the title line the work's text carries.
download_sources.py keeps a page only when that line is in it.

Usage:
    from source_registry import SOURCES, get_sources_by_category
"""

# Categories
ANCIENT = "ancient"
PATRISTIC = "patristic"
MODERN = "modern"

SOURCES = {
    # =========================================================================
    #  ANCIENT PRIMARY SOURCES
    # =========================================================================

    "josephus:war": {
        "title": "The Jewish War",
        "author": "Flavius Josephus",
        "category": ANCIENT,
        "translation": "William Whiston (1895)",
        "urls": {
            "book1": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D1",
            "book2": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2",
            "book3": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D3",
            "book4": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D4",
            "book5": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D5",
            "book6": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D6",
            "book7": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D7",
        },
        # book6.txt carries only sparse section markers, so these sections
        # are located by their Whiston wording.
        "passage_hints": {
            312: [r"governor of the habitable earth"],
            "6.300--309": [r"one\s+Jesus,\s+the\s+son\s+of\s+Ananus"],
        },
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "josephus:ant": {
        "title": "Jewish Antiquities",
        "author": "Flavius Josephus",
        "category": ANCIENT,
        "translation": "William Whiston (1895)",
        "urls": {
            f"book{i}": f"https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0146%3Abook%3D{i}"
            for i in range(1, 21)
        },
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "josephus:apion": {
        "title": "Against Apion",
        "author": "Flavius Josephus",
        "category": ANCIENT,
        "translation": "William Whiston (1895)",
        "urls": {
            "book1": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0216%3Abook%3D1",
            "book2": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0216%3Abook%3D2",
        },
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b(\d+)\.\s)",
    },

    "josephus:life": {
        "title": "Life of Flavius Josephus",
        "author": "Flavius Josephus",
        "category": ANCIENT,
        "translation": "William Whiston (1895)",
        "urls": {
            "full": "https://lexundria.com/j_vit/1-430/wst",
        },
        "section_pattern": r"\b(\d+)\b",
    },

    "tacitus:annals": {
        "title": "Annals",
        "author": "Cornelius Tacitus",
        "category": ANCIENT,
        "translation": "Alfred John Church and William Jackson Brodribb (1876)",
        "urls": {
            "book1": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/1A*.html",
            "book4": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0078%3Abook%3D4%3Achapter%3D53",
            "book11": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/11A*.html",
            "book12": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/12A*.html",
            "book13": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/13A*.html",
            "book14": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/14A*.html",
            "book15": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/15A*.html",
            "book15b": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/15B*.html",
            "book16": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Annals/16*.html",
        },
        "note": "book4 points to Perseus's single-chapter page for 4.53 (Agrippina's memoirs); expand book4 before citing other Book 4 chapters.",
        "alt_urls": {
            "full": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0078",
        },
        # Book 15 is split across two pages: book15.txt holds chapters 1-32 and
        # book15b.txt chapters 33-47. The book-number search reaches book15.txt
        # first and stops on footnote marker 44 in chapter 25, so the hint pins
        # 15.44 to the second page.
        "passage_hints": {
            "4.53": [r"found in the memoirs of the younger Agrippina,\s+the mother of the emperor"],
            "15.44": [r"whom the crowd styled Christians"],
        },
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "tacitus:histories": {
        "title": "Histories",
        "author": "Cornelius Tacitus",
        "category": ANCIENT,
        "translation": "Clifford H. Moore (Loeb, 1925–1931)",
        "urls": {
            # LacusCurtius splits each book across lettered pages; every
            # page is listed so no chapter range is silently missing
            # (4A alone covers only chapters 1-37 of book 4's 86).
            "book1a": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/1A*.html",
            "book1b": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/1B*.html",
            "book2a": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/2A*.html",
            "book2b": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/2B*.html",
            "book3a": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/3A*.html",
            "book3b": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/3B*.html",
            "book3c": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/3C*.html",
            "book4a": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/4A*.html",
            "book4b": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/4B*.html",
            "book4c": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/4C*.html",
            "book4d": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/4D*.html",
            "book5a": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/5A*.html",
            "book5b": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Tacitus/Histories/5B*.html",
        },
        "alt_urls": {
            "full": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0080",
        },
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b(\d+)\.\s)",
    },

    "suetonius:claudius": {
        "title": "Life of Claudius",
        "author": "Gaius Suetonius Tranquillus",
        "category": ANCIENT,
        "translation": "J. C. Rolfe (Loeb, 1914)",
        "urls": {
            "full": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Suetonius/12Caesars/Claudius*.html",
        },
        "alt_urls": {
            "full": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0132%3Alife%3Dcl.",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "pliny:nh": {
        "title": "Natural History",
        "author": "Pliny the Elder",
        "category": ANCIENT,
        "translation": "John Bostock and H. T. Riley (1855) / H. Rackham (Loeb, 1952, book 7)",
        "urls": {
            "book5": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D5",
            "book10": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D10",
            "book36": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D36",
            "book37": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D37",
            # Book 2 at its book URL returns only Bostock's first chunk, so the
            # chapter that carries 2.231 (Bostock 2.106, wonders of springs) is fetched.
            "book2": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D2%3Achapter%3D106",
            "book7": "https://www.attalus.org/translate/pliny_hn7a.html",
            "book31": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D31",
        },
        "section_pattern": r"\b(\d+)\.\s",
        # Perseus Bostock numbers chapters, not Loeb sections, so 2.231 and
        # 31.16 (Bostock 2.106 and 31.13, Andros wine spring) are located by
        # wording; book7 (Attalus/Rackham) pins 7.20 (Pyrrhus's right-foot toe).
        "passage_hints": {
            60: [r"reckoned among the most sacred gems", r"HAMMONIS CORNU"],
            231: [r"In the island of Andros,"],
            16: [r"Andros, consecrated to Father Liber, from which wine flows"],
            "7.20": [r"in the great toe of his right foot, to touch which was a cure for inflammation of the spleen"],
        },
    },

    "pliny:letters": {
        "title": "Letters",
        "author": "Pliny the Younger",
        "category": ANCIENT,
        "translation": "Betty Radice (Penguin, 1963) / Melmoth-Hutchinson (1746)",
        "urls": {
            "book10": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0139%3Abook%3D10",
        },
        "section_pattern": r"(?:Letter\s+\d+|\b(\d+)\.\s)",
        "passage_hints": {
            52: [r"Praeivimus", r"servasti"],
            96: [r"Cognitionibus", r"Christianis\s+interfui"],
            97: [r"Conquirendi"],
        },
    },

    "plutarch:lives": {
        "title": "Parallel Lives",
        "author": "Plutarch",
        "category": ANCIENT,
        "translation": "Bernadotte Perrin (Loeb, 1914-1926)",
        "urls": {
            "sertorius": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Sertorius*.html",
            "caesar": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Caesar*.html",
            "alexander_1": "https://penelope.uchicago.edu/Thayer/e/roman/texts/plutarch/lives/alexander*/3.html",
            "alexander_2": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Alexander*/4.html",
            "alexander_3": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Alexander*/5.html",
            "alexander_4": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Alexander*/6-7.html",
            "alexander_5": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Alexander*/8.html",
            "pompey": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Pompey*.html",
            "lysander": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Lysander*.html",
            "sulla": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Sulla*.html",
            "pyrrhus": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0060%3Achapter%3D3",
            "cleomenes": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0018%3Achapter%3D39",
            "artaxerxes": "https://raw.githubusercontent.com/PerseusDL/canonical-greekLit/master/data/tlg0007/tlg064/tlg0007.tlg064.perseus-eng2.xml",
        },
        "alt_urls": {
            "full": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0002",
        },
        "note": "pyrrhus and cleomenes fetch single-chapter Perseus pages (Pyrrhus 3 and Cleomenes 39).",
        "section_pattern": r"\b(\d+)\.\s",
        # Thayer pages print Loeb page numbers beside the chapter numbers, so
        # a bare chapter number lands on the wrong passage. Every bare [27]
        # cite is to the Life of Alexander.
        "passage_hints": {
            27: [r"salutation from the god as from a father"],
            "Lysander 28.4": [r"spring called Cissusa"],
            "Pyrrhus 3.4--5": [r"People of a splenetic habit believed that he cured their ailment"],
            "Pyrrhus 3": [r"People of a splenetic habit believed that he cured their ailment"],
            "Cleomenes 39": [r"saw a serpent of great size coiling itself about the head"],
            "Artaxerxes 3": [r"expedition to Pasargadae, that he might receive the royal initiation"],
        },
    },

    "plutarch:antony": {
        "title": "Life of Antony",
        "author": "Plutarch",
        "category": ANCIENT,
        "translation": "Bernadotte Perrin (Loeb, 1920)",
        "urls": {
            "chapter36": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0007%3Achapter%3D36",
            "chapter61": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0007%3Achapter%3D61",
            "chapter66": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0007%3Achapter%3D66",
            "chapter68": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0007%3Achapter%3D68",
        },
        "alt_urls": {
            "full": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Lives/Antony*.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            36: [r"Antigonus the Jew, whom he brought forth and beheaded"],
            "36.2": [r"Antigonus the Jew, whom he brought forth and beheaded"],
            61: [r"Of subject kings who fought with him"],
            66: [r"the sixty ships of Cleopatra"],
            68: [r"three hundred ships were captured"],
        },
    },

    "plutarch:deiside": {
        "title": "Isis and Osiris (De Iside et Osiride)",
        "author": "Plutarch",
        "category": ANCIENT,
        "translation": "Frank Cole Babbitt (Loeb, 1936)",
        "urls": {
            "partA": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Moralia/Isis_and_Osiris*/A.html",
            "partB": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Moralia/Isis_and_Osiris*/B.html",
            "partC": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Moralia/Isis_and_Osiris*/C.html",
            "partD": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Moralia/Isis_and_Osiris*/D.html",
        },
        "section_pattern": r"\b(\d+)\b",
        # Loeb page numbers share the bare-number pattern with the chapters.
        "passage_hints": {
            54: [r"that is to say Reason, testifies"],
        },
    },

    "proclus:intimaeum": {
        "title": "The Commentaries of Proclus on the Timaeus of Plato",
        "author": "Proclus",
        "category": ANCIENT,
        "translation": "Thomas Taylor (1820)",
        "urls": {
            "vol1": "https://archive.org/download/proclusontimaeus01procuoft/"
                    "proclusontimaeus01procuoft_djvu.txt",
        },
        "section_pattern": r"\b(\d+)\b",
    },

    "apuleius:metamorphoses": {
        "title": "The Golden Asse (Metamorphoses)",
        "author": "Apuleius",
        "category": ANCIENT,
        "translation": "William Adlington (1566)",
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/1666/pg1666.txt",
        },
        "section_pattern": r"\b(\d+)\b",
        "passage_hints": {
            3: [r"resembling the light of the Moone"],
            5: [r"call mee Queene Isis", r"naturall mother of all things"],
        },
    },

    "diodorus:library": {
        "title": "Library of History",
        "author": "Diodorus Siculus",
        "category": ANCIENT,
        "translation": "C. H. Oldfather (Loeb, 1933)",
        "urls": {
            "book1A": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Diodorus_Siculus/1A*.html",
            "book1B": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Diodorus_Siculus/1B*.html",
            "book1C": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Diodorus_Siculus/1C*.html",
            "book3E": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Diodorus_Siculus/3E*.html",
            "book40": "https://www.attalus.org/translate/diodorus40.html",
        },
        "section_pattern": r"\b(\d+)\b",
        "passage_hints": {
            "1.53.7--1.54.2": [r"held for some crime against the king"],
            "3.66.2": [r"a fountain of wine,", r"of unusually sweet fragrance"],
            "40.3": [r"This is what Moses has heard from God and proclaims to the Jews"],
            11: [r"horns on her head", r"the moon is crescent-shaped"],
            22: [r"vow never to marry another man"],
            27: [r"queen of every land", r"mother of Horus the king"],
        },
    },

    "cassiusdio:romanhistory": {
        "title": "Roman History",
        "author": "Cassius Dio",
        "category": ANCIENT,
        "translation": "Earnest Cary (Loeb, 1914-1927) / Perseus Greek (books 49, 53)",
        "urls": {
            "book37": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Cassius_Dio/37*.html",
            "book49": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0593%3Abook%3D49%3Achapter%3D22",
            "book51": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Cassius_Dio/51*.html",
            "book53": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A2008.01.0593%3Abook%3D53%3Achapter%3D16",
            "book60": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Cassius_Dio/60*.html",
            # Thayer's page split does not follow Cary's book numbering here:
            # the passage Cary prints as 66.15 (Berenice in the palace) sits on
            # the "65" page, while the "66" page begins at Cary 66.17.
            "book65": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Cassius_Dio/65*.html",
            "book66": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Cassius_Dio/66*.html",
        },
        "note": "book49 and book53 fetch single-chapter Perseus Greek pages (49.22 and 53.16).",
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            15: [r"Berenice was at the very height of her power"],
            "49.22.6": [r"σταυρῷ"],
            "53.16": [r"Αὔγουστος"],
        },
    },

    "polybius:histories": {
        "title": "Histories",
        "author": "Polybius",
        "category": ANCIENT,
        "translation": "Evelyn S. Shuckburgh (1889)",
        "urls": {
            **{
                f"book{i}": f"https://penelope.uchicago.edu/Thayer/e/roman/texts/polybius/{i}*.html"
                for i in range(1, 7)
            },
            "book16": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0234%3Abook%3D16%3Achapter%3D25",
            "book25": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0234%3Abook%3D25%3Achapter%3D3",
            "book39": "https://penelope.uchicago.edu/Thayer/e/roman/texts/polybius/39*.html",
        },
        "alt_urls": {
            "full": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0234",
        },
        "note": "book16 and book25 fetch the single-chapter Perseus pages for 16.25 and 25.3.",
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            2: [r"capture of Corinth"],
            "16.25": [r"The Athenian people sent envoys to king Attalus"],
            "25.3.1--3": [r"released from their debts to the Royal exchequer"],
        },
    },

    "cicero:philippics": {
        "title": "Philippics",
        "author": "Marcus Tullius Cicero",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1903)",
        "urls": {
            "full": "https://www.attalus.org/cicero/philippic13.html",
        },
        "note": "Downloading Philippic 13 (the cited one). W.C.A. Ker translation (1926).",
        "section_pattern": r"(?:Philippic\s+\d+|\b(\d+)\.\s)",
    },

    "cicero:catilinam": {
        "title": "In Catilinam",
        "author": "Marcus Tullius Cicero",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1903)",
        "urls": {
            "full": "https://www.attalus.org/cicero/catilina2.html",
        },
        "note": "Second Catilinarian Oration (the cited one).",
        "section_pattern": r"\[(\d+)\]",
    },

    "seneca:epistles": {
        "title": "Epistulae Morales ad Lucilium",
        "author": "Lucius Annaeus Seneca",
        "category": ANCIENT,
        "translation": "Richard M. Gummere (Loeb, 1917-1925)",
        "urls": {
            "full": "https://en.wikisource.org/wiki/Moral_letters_to_Lucilius/Letter_101",
            "letter90": "https://en.wikisource.org/wiki/Moral_letters_to_Lucilius/Letter_90",
        },
        "note": "Downloading Epistles 101 and 90 (the cited ones). Gummere translation on Wikisource.",
        "passage_hints": {
            "90.14": [r"drink water from the hollow of his hand"],
        },
        "section_pattern": r"(?:Letter\s+\d+|Epistle\s+\d+|\b(\d+)\.\s)",
    },

    "xenophon:memorabilia": {
        "title": "Memorabilia",
        "author": "Xenophon",
        "category": ANCIENT,
        "translation": "H. G. Dakyns (1897)",
        "urls": {
            "full": "https://www.gutenberg.org/files/1177/1177-h/1177-h.htm",
        },
        "note": "Project Gutenberg. Dakyns translation. All 4 books on single page.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "xenophon:cyropaedia": {
        "title": "Cyropaedia",
        "author": "Xenophon",
        "category": ANCIENT,
        "translation": "H. G. Dakyns, rev. F. M. Stawell (1897)",
        "urls": {
            "full": "https://www.gutenberg.org/files/2085/2085-h/2085-h.htm",
        },
        "note": "Project Gutenberg. All 8 books on single page.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b(\d+)\.\s)",
    },

    "herodotus:histories": {
        "title": "Histories",
        "author": "Herodotus",
        "category": ANCIENT,
        "translation": "G. C. Macaulay (1890)",
        "urls": {
            "full": "https://www.gutenberg.org/files/2707/2707-h/2707-h.htm",
        },
        "note": "Project Gutenberg. Macaulay translation. All 9 books on single page.",
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            # A bare "55." matches book 1's chapter 55 (Croesus) first;
            # the cited 2.55 is the Dodona doves account.
            55: [r"heard from the priests at Thebes"],
        },
    },

    "epictetus:discourses": {
        "title": "Discourses",
        "author": "Epictetus (recorded by Arrian)",
        "category": ANCIENT,
        "translation": "George Long (1877)",
        "urls": {
            "full": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0236",
        },
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "strabo:geography": {
        "title": "Geography",
        "author": "Strabo",
        "category": ANCIENT,
        "translation": "H. L. Jones (Loeb, 1917-1932)",
        "urls": {
            "book11ch9": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0239%3Abook%3D11%3Achapter%3D9",
            "book16ch1": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Strabo/16A*.html",
            "book16ch2": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Strabo/16B*.html",
            "book16ch3": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Strabo/16C*.html",
            "book17ch1a": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Strabo/17A1*.html",
            "book17ch1b": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Strabo/17A2*.html",
        },
        # The three book-16 files split by chapter, but the locator searches them
        # in name order, so a bare section number can match in the wrong chapter
        # file. The hints pin the cited passages to their actual text.
        "passage_hints": {
            7: [r"Typhon \(who, they add, was a dragon\)", r"formerly called Typhon"],
            16: [r"The lake is called Gennesaritis"],
            "11.9.3": [r"council of the Parthians is composed of two classes"],
        },
        "note": "Downloading books 11 (Parthia) and 16-17 (Near East, Egypt) as most relevant to manuscript.",
        "section_pattern": r"\b(\d+)\.\s",
    },

    "lucian:peregrinus": {
        "title": "The Passing of Peregrinus",
        "author": "Lucian of Samosata",
        "category": ANCIENT,
        "translation": "A. M. Harmon (Loeb, 1936)",
        "urls": {
            "full": "https://www.sacred-texts.com/cla/luc/wl4/wl420.htm",
        },
        "alt_urls": {
            "full": "https://en.wikisource.org/wiki/The_Works_of_Lucian_of_Samosata/The_Death_of_Peregrine",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "quintilian:declamation": {
        "title": "Declamationes Minores",
        "author": "Quintilian (attributed)",
        "category": ANCIENT,
        "translation": "Latin text (Winterbottom edition, 1984)",
        "urls": {
            "full": "https://latin.packhum.org/loc/1002/2/60",
        },
        "note": "PHI Latin Texts. Declamation 274 (Latin). No public domain English translation exists.",
        "section_pattern": r"\b(\d+)\.\s",
    },

    "quintilian:institutio": {
        "title": "Institutio Oratoria",
        "author": "Marcus Fabius Quintilianus",
        "category": ANCIENT,
        "translation": "H. E. Butler (Loeb, 1920-1922)",
        "urls": {
            "book4": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Quintilian/Institutio_Oratoria/4A*.html",
            "book9": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Quintilian/Institutio_Oratoria/9C*.html",
        },
        "note": "LacusCurtius. Downloading the preface and chapter 1 of book 4 and chapter 3 of book 9 (the cited ones).",
        "passage_hints": {
            "4.pr.2": [r"Domitianus Augustus has entrusted me"],
            "9.3.46": [r"another book of the orations against Catiline"],
        },
        "section_pattern": r"\b(\d+)\s",
    },

    # --- Egyptian Primary Texts ---

    "pyramidtexts": {
        "title": "Pyramid Texts",
        "author": "Ancient Egyptian",
        "category": ANCIENT,
        "translation": "Samuel A. B. Mercer (1952)",
        "urls": {
            "full": "https://archive.org/stream/pyramidtextsmercer/Pyramid%20Texts%20Mercer_djvu.txt",
        },
        "note": "Archive.org DjVu text of Mercer's complete translation. All utterances (1-759).",
        "section_pattern": r"(?:Utterance\s+\d+|\b(\d+)\.\s)",
    },

    "coffintexts": {
        "title": "Coffin Texts",
        "author": "Ancient Egyptian",
        "category": ANCIENT,
        "translation": "R. O. Faulkner (1973-1978)",
        "urls": {
            "vol1": "https://archive.org/download/TheAncientEgyptianCoffin1/The%20ancient%20Egyptian%20coffin1_djvu.txt",
            "vol3": "https://archive.org/download/TheAncientEgyptianCoffin1/The_ancient_Egyptian%20coffin%20texts3_djvu.txt",
        },
        "note": "Archive.org DjVu text of Faulkner translation. Vol 1: Spells 1-354, Vol 3: Spells 788-1185. "
                "Spells 80 and 335 in vol1, Spell 1130 in vol3.",
        "section_pattern": r"(?:SPELL\s+\d+|Spell\s+\d+|\b(\d+)\.\s)",
    },

    "bookofthedead": {
        "title": "Book of the Dead",
        "author": "Ancient Egyptian",
        "category": ANCIENT,
        "translation": "P. Le Page Renouf and E. Naville (1904)",
        "urls": {
            "full": "https://www.gutenberg.org/files/69566/69566-h/69566-h.htm",
        },
        "note": "Project Gutenberg. Complete Renouf-Naville translation. Chapters 1-186.",
        "section_pattern": r"(?:Chapter\s+\d+|CHAPTER\s+\d+|Spell\s+\d+|\b(\d+)\.\s)",
    },

    "shabaka:memphite": {
        "title": "Memphite Theology (Shabaka Stone)",
        "author": "Ancient Egyptian",
        "category": ANCIENT,
        "translation": "M. Lichtheim (Ancient Egyptian Literature, vol. 1, 1973)",
        "urls": {
            "full": "https://www.attalus.org/egypt/shabaka_stone.html",
        },
        "note": "BM EA 498. Lichtheim translation on attalus.org. Creation by divine speech (Ptah).",
        "section_pattern": r"\b(\d+)\.\s",
    },

    "hymn:aten": {
        "title": "Great Hymn to the Aten",
        "author": "Ancient Egyptian (attributed to Akhenaten)",
        "category": ANCIENT,
        "translation": "John A. Wilson / Lichtheim",
        "urls": {
            "full": "https://en.wikisource.org/wiki/Great_Hymn_to_Aten",
        },
        "note": "Wikisource. Amarna tomb of Ay, c. 1350 BC.",
        "section_pattern": r"\b(\d+)\.\s",
    },

    "dailyritual:amun": {
        "title": "Daily Temple Ritual of Amun (Papyrus Berlin 3055)",
        "author": "Ancient Egyptian",
        "category": ANCIENT,
        "translation": "Alexandre Moret, Le rituel du culte divin journalier en Égypte (1902)",
        "urls": {
            "full": "https://archive.org/download/lerituelduculted00more/lerituelduculted00more_djvu.txt",
        },
        "note": "Archive.org DjVu text of Alexandre Moret (1902), Annales du Musée Guimet 14, editing and translating Papyrus Berlin 3055 (Karnak, 22nd Dynasty).",
        "section_pattern": r"(?:^|\n)\s*(\d+)\.\s*\(",
        "passage_hints": {
            9: [r"c['’]est\s+le\s+roi\s+qui\s+m['’]envoie"],
            11: [r"je\s+marche\.\s+C['’]est\s+le\s+roi\s+qui\s+m['’]envoie"],
            "9, 11": [r"c['’]est\s+le\s+roi\s+qui\s+m['’]envoie"],
        },
    },

    "rosetta:decree": {
        "title": "Decree of Memphis (Rosetta Stone, OGIS 90)",
        "author": "Ptolemaic Priests of Memphis",
        "category": ANCIENT,
        "translation": "C. Andrews (Greek text: Dittenberger, OGIS 90)",
        "urls": {
            "full": "https://www.attalus.org/egypt/rosettastone.html",
        },
        "note": "Attalus.org English translation of the Greek section of the Rosetta Stone (BM EA 24, 196 BC, OGIS 90).",
        "section_pattern": r"\{(\d+)",
        "passage_hints": {
            "line 3": [r"the living image of"],
            "lines 4--8": [r"the kingship in which he succeeded his father"],
            "lines 12--14": [r"some he has wholly remitted"],
            3: [r"the living image of"],
        },
    },

    "ptebt:1.5": {
        "title": "Amnesty Decrees of 118 BC (P.Tebt. I 5 / C.Ord.Ptol. 53)",
        "author": "Ptolemy VIII Euergetes II, Cleopatra II, and Cleopatra III",
        "category": ANCIENT,
        "translation": "A. S. Hunt and C. C. Edgar (Select Papyri Vol. 2, Loeb 1934, no. 210)",
        "urls": {
            "full": "https://www.attalus.org/docs/select2/p210.html",
        },
        "note": "Attalus.org English translation (Select Papyri 2.210) of P.Tebt. I 5 (C.Ord.Ptol. 53), an amnesty for offences up to 9 Pharmouthi of year 52, 28 April 118 BC.",
        "section_pattern": r"\b(\d+)\b",
        "passage_hints": {
            "lines 1--5": [r"proclaim an amnesty to all their subjects"],
        },
    },

    # --- Additional Ancient Sources ---

    "livy:aburbe": {
        "title": "Ab Urbe Condita (From the Founding of the City)",
        "author": "Titus Livius (Livy)",
        "category": ANCIENT,
        "translation": "Rev. Canon Roberts (1905)",
        "urls": {
            "full": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0026",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "suetonius:caesars": {
        "title": "Lives of the Caesars (De Vita Caesarum)",
        "author": "Gaius Suetonius Tranquillus",
        "category": ANCIENT,
        "translation": "J. C. Rolfe (Loeb, 1914)",
        "urls": {
            "julius": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Suetonius/12Caesars/Julius*.html",
            "augustus": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Suetonius/12Caesars/Augustus*.html",
            "vespasian": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Suetonius/12Caesars/Vespasian*.html",
            "titus": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Suetonius/12Caesars/Titus*.html",
            "nero": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Suetonius/12Caesars/Nero*.html",
        },
        # Within nero.txt the bare number 16 first matches a footnote marker,
        # so the hint pins Nero 16 to the sentence on the Christians in 16.2.
        "passage_hints": {
            "Nero 16": [r"Punishment was inflicted on the Christians"],
            "Augustus 94": [r"senate in consternation decreed that no male child"],
            "Augustus 100.4": [r"who took oath that he had seen the form of the Emperor"],
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "achillestatius:leucippe": {
        "title": "Leucippe and Clitophon",
        "author": "Achilles Tatius",
        "category": ANCIENT,
        "translation": "S. Gaselee (Loeb, 1917)",
        "urls": {
            "full": "https://www.gutenberg.org/files/58476/58476-h/58476-h.htm",
        },
        "note": "Project Gutenberg. Greek novel with burial/resurrection themes.",
        "section_pattern": r"\b(\d+)\.\s",
    },

    # --- Greek Classical Literature ---

    "homer:iliad": {
        "title": "Iliad",
        "author": "Homer",
        "category": ANCIENT,
        "translation": "Edward, Earl of Derby (1864)",
        "urls": {
            "full": "https://www.gutenberg.org/files/6150/6150-h/6150-h.htm",
        },
        "note": "Project Gutenberg #6150, Derby blank-verse translation. All "
                "24 books, no line-number markers.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b(\d+)\.\s)",
        "passage_hints": {
            # Derby's verse carries no line numbers; 16.233 is Achilles'
            # prayer to Zeus of Dodona.
            233: [r"Dodona.s Lord, Pelasgian"],
        },
    },

    "homer:odyssey": {
        "title": "Odyssey",
        "author": "Homer",
        "category": ANCIENT,
        "translation": "Samuel Butler (1900)",
        "urls": {
            "full": "https://www.gutenberg.org/files/1727/1727-h/1727-h.htm",
        },
        "note": "Project Gutenberg. Butler prose translation. All 24 books.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b(\d+)\.\s)",
        "passage_hints": {
            9: [r"my name is Noman", r"Noman is killing me"],
            10: [r"turned them into pigs", r"turning all my men into pigs"],
        },
    },

    "aeschylus:prometheus": {
        "title": "Prometheus Bound",
        "author": "Aeschylus",
        "category": ANCIENT,
        "translation": "E. D. A. Morshead (1908)",
        "urls": {
            "full": "https://classics.mit.edu/Aeschylus/prometheus.html",
        },
        "note": "MIT Internet Classics Archive.",
        "section_pattern": r"\b(\d+)\b",
    },

    "aeschylus:persians": {
        "title": "The Persians",
        "author": "Aeschylus",
        "category": ANCIENT,
        "translation": "Robert Potter (1882)",
        "urls": {
            "full": "https://classics.mit.edu/Aeschylus/persians.html",
        },
        "note": "MIT Internet Classics Archive.",
        "section_pattern": r"\b(\d+)\b",
    },

    "euripides:bacchae": {
        "title": "The Bacchae",
        "author": "Euripides",
        "category": ANCIENT,
        "translation": "Gilbert Murray (1906)",
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/35173/pg35173-images.html",
        },
        "note": "Project Gutenberg. Gilbert Murray verse translation.",
        "section_pattern": r"\b(\d+)\b",
        "passage_hints": {
            434: [
                r"never flinched, nor thought to flee",
                r"bind me not.*reason addressing madness",
            ],
            443: [r"fetter and manacle", r"bars slid back untouched"],
            576: [
                r"Spirit of the Chained Earthquake",
                r"Earthquake suddenly shakes",
            ],
        },
    },

    "plato:apology": {
        "title": "Apology",
        "author": "Plato",
        "category": ANCIENT,
        "translation": "Benjamin Jowett (1871)",
        "urls": {
            "full": "https://classics.mit.edu/Plato/apology.html",
        },
        "note": "MIT Internet Classics Archive.",
        "section_pattern": r"\b(\d+)[a-e]?\b",
    },

    "plato:republic": {
        "title": "Republic",
        "author": "Plato",
        "category": ANCIENT,
        "translation": "Benjamin Jowett (1871)",
        "urls": {
            "full": "https://www.gutenberg.org/files/1497/1497-h/1497-h.htm",
        },
        "note": "Project Gutenberg. Jowett translation. All 10 books. Citations: [342e--345d] = Book I (shepherd-ruler argument), [473c--d] = Book V (philosopher-king), [514a-520a] = Book VII (Cave allegory).",
        "section_pattern": r"\b(\d+)[a-e]?\b",
        "passage_hints": {
            "342e--345d": [
                r"shepherd is concerned only with the good of his subjects",
            ],
            "1.345c--e": [r"shepherd is concerned only with the good of his subjects"],
            345: [r"shepherd is concerned only with the good of his subjects"],
            "2.361e--362a": [r"just man will be scourged, racked, bound", r"at last be crucified"],
            361: [r"just man will be scourged, racked, bound", r"at last be crucified"],
            "473c--d": [
                r"Until philosophers are kings",
            ],
            514: [
                r"underground den.*open towards the light",
                r"BOOK VII.*enlightenment",
            ],
        },
    },

    "plato:statesman": {
        "title": "Statesman",
        "author": "Plato",
        "category": ANCIENT,
        "translation": "Benjamin Jowett (1871)",
        "urls": {
            "full": "https://classics.mit.edu/Plato/stateman.html",
        },
        "note": "MIT Internet Classics Archive. Note: MIT spells it 'stateman'.",
        "section_pattern": r"\b(\d+)[a-e]?\b",
        "passage_hints": {
            275: [r"God himself was their shepherd"],
        },
    },

    "phaedrus:fables": {
        "title": "Fables",
        "author": "Phaedrus",
        "category": ANCIENT,
        "translation": "Henry Thomas Riley (London: George Bell & Sons, 1887)",
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/25512/pg25512.txt",
        },
        "note": "Project Gutenberg eBook 25512: Riley's prose translation, "
                "followed by Christopher Smart's verse translation. Fable 1.2, "
                "The Frogs asking for a King, has Aesop answer the Athenians' "
                "complaint of servitude under Pisistratus with a fable. Riley's "
                "note to Fable 1.2 dates the first two books to the time of "
                "Augustus and Tiberius.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|FABLE\s+[IVXLC]+)",
        "passage_hints": {
            "1.2": [r"Athenians\s+were\s+lamenting"],
        },
    },

    "aristotle:poetics": {
        "title": "Poetics",
        "author": "Aristotle",
        "category": ANCIENT,
        "translation": "S. H. Butcher (1895)",
        "urls": {
            "part1": "https://classics.mit.edu/Aristotle/poetics.1.1.html",
            "part2": "https://classics.mit.edu/Aristotle/poetics.2.2.html",
            "part3": "https://classics.mit.edu/Aristotle/poetics.3.3.html",
        },
        "note": "MIT Internet Classics Archive.",
        "section_pattern": r"\b(\d+)[a-b]?\b",
        "passage_hints": {
            1453: [r"error or frailty"],
        },
    },

    "aristotle:ethics": {
        "title": "Nicomachean Ethics",
        "author": "Aristotle",
        "category": ANCIENT,
        "translation": "W. D. Ross (1908)",
        "urls": {
            "book1": "https://classics.mit.edu/Aristotle/nicomachaen.1.i.html",
            "book2": "https://classics.mit.edu/Aristotle/nicomachaen.2.ii.html",
            "book3": "https://classics.mit.edu/Aristotle/nicomachaen.3.iii.html",
            "book4": "https://classics.mit.edu/Aristotle/nicomachaen.4.iv.html",
            "book5": "https://classics.mit.edu/Aristotle/nicomachaen.5.v.html",
            "book6": "https://classics.mit.edu/Aristotle/nicomachaen.6.vi.html",
            "book7": "https://classics.mit.edu/Aristotle/nicomachaen.7.vii.html",
            "book8": "https://classics.mit.edu/Aristotle/nicomachaen.8.viii.html",
            "book9": "https://classics.mit.edu/Aristotle/nicomachaen.9.ix.html",
            "book10": "https://classics.mit.edu/Aristotle/nicomachaen.10.x.html",
        },
        "note": "MIT Internet Classics Archive. All 10 books on single page.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b(\d+)\b)",
    },

    "aratus:phaenomena": {
        "title": "Phaenomena",
        "author": "Aratus",
        "category": ANCIENT,
        "translation": "G. R. Mair (Loeb, 1921)",
        "urls": {
            "full": "https://www.theoi.com/Text/AratusPhaenomena.html",
        },
        "note": "Theoi.com, Mair's Loeb translation. Verse astronomical poem; "
                "line 5 cited in Acts 17:28. The old attalus.org/old/aratus1.html "
                "URL serves Plutarch's Life of Aratus of Sicyon, a different work.",
        "section_pattern": r"\b(\d+)\b",
        # Theoi groups verses as [1], [10], ...; line 5 sits inside the [1]
        # block, so the locator needs the passage itself.
        "passage_hints": {
            5: [r"his offspring"],
        },
    },

    "demosthenes:olynthiac2": {
        "title": "Second Olynthiac",
        "author": "Demosthenes",
        "category": ANCIENT,
        "translation": "A. W. Pickard-Cambridge (1912)",
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/9060/pg9060.txt",
        },
        "note": "Gutenberg #9060 holds several speeches with sections marked {N}; "
                "the numbers repeat from speech to speech, so the locator needs "
                "the passage itself.",
        "section_pattern": r"\{(\d+)\}",
        "passage_hints": {
            10: [r"the foundations that"],
        },
    },

    "demosthenes:philippic1": {
        "title": "First Philippic",
        "author": "Demosthenes",
        "category": ANCIENT,
        "translation": "A. W. Pickard-Cambridge (1912)",
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/9060/pg9060.txt",
        },
        "note": "Same Gutenberg volume as demosthenes:olynthiac2; section numbers "
                "repeat across its speeches, so the locator needs the passage itself.",
        "section_pattern": r"\{(\d+)\}",
        "passage_hints": {
            40: [r"barbarians in a"],
        },
    },

    "dittenberger:ogis": {
        "title": "Orientis Graeci Inscriptiones Selectae",
        "author": "Wilhelm Dittenberger (ed.)",
        "category": ANCIENT,
        "translation": "Greek text with Latin commentary (1903-1905)",
        "urls": {
            "vol1": "https://archive.org/download/orientisgraeciin01dittuoft/orientisgraeciin01dittuoft_djvu.txt",
            "vol2": "https://archive.org/download/orientisgraeciin02dittuoft/orientisgraeciin02dittuoft_djvu.txt",
        },
        "note": "Archive.org OCR text. Vol. 1 holds nos. 1-434, vol. 2 nos. 435-772. "
                "No. 458 is the Priene calendar decree for Augustus (I.Priene 105).",
        "section_pattern": r"^\s*(\d{1,3})\s",
        "passage_hints": {
            55: [r"ἔδοξε Τελμησσέων"],
            90: [r"Βασιλεύοντος τοῦ νέου.*παραλαβόντος τὴν βασιλείαν"],
            233: [r"Νιχάτορος καὶ Ἀντιόχου"],
            332: [r"^\s*ἀπαντῆσαι\s.*προγεγραμμένους\s+ἱερεῖς"],
            339: [r"339\s+Tabula marmorea,\s*inventa Sesti"],
            458: [r"εὐανγελ"],
            472: [r"472\s+Magna basis marmoris"],
            556: [r"διὰ προγόνων ὑπάρχοντα.*λυχιαρχήσαντα"],
            771: [r"ἐπειδὴ τῶν προγόνων.*βασιλέως Φαρνάχου"],
        },
    },

    "thucydides:peloponnesian": {
        "title": "History of the Peloponnesian War",
        "author": "Thucydides",
        "category": ANCIENT,
        "translation": "Richard Crawley (1874)",
        "urls": {
            "full": "https://www.gutenberg.org/files/7142/7142-h/7142-h.htm",
        },
        "note": "Project Gutenberg. Crawley translation. All 8 books.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    # --- More Greco-Roman ---

    "appian:romanhistory": {
        "title": "Roman History (Civil Wars, Syrian Wars)",
        "author": "Appian of Alexandria",
        "category": ANCIENT,
        "translation": "Horace White (Loeb, 1912-1913)",
        "urls": {
            "civilwars1": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Appian/Civil_Wars/1*.html",
            "civilwars2": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Appian/Civil_Wars/2*.html",
            "civilwars3": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Appian/Civil_Wars/3*.html",
            "civilwars4": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Appian/Civil_Wars/4*.html",
            "civilwars5": "https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Appian/Civil_Wars/5*.html",
            # LacusCurtius has no Syrian Wars.
            "syrianwars_12": "https://www.livius.org/sources/content/appian/appians-histories?level=12.12",
        },
        "note": "LacusCurtius for Civil Wars books 1-5, Livius for Syrian Wars 56-60. White translation.",
        "section_pattern": r"\b(\d+)\.\s",
        # A bare "56" lands on the list of section numbers above the Livius
        # text. The text itself marks the section "[11.56]", a marker the
        # section search does not read, so each cited section of this page
        # needs a hint of its own.
        "passage_hints": {
            "Syrian Wars 56": [r"ruler of a larger part of his dominions"],
        },
    },

    "diogenes:lives": {
        "title": "Lives of Eminent Philosophers",
        "author": "Diogenes Laertius",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1853)",
        "urls": {
            "full": "https://www.gutenberg.org/files/57342/57342-h/57342-h.htm",
        },
        "note": "Project Gutenberg. All 10 books. Citation [7.134-147] = Book VII (Zeno/Stoics).",
        "passage_hints": {
            "6.37": [r"child drinking out of its hands"],
            "6.38": [r"Houseless and citiless"],
            "6.58": [r"reproached for eating in"],
            "6.61": [r"eating his dinner in the market-place"],
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philostratus:apollonius": {
        "title": "Life of Apollonius of Tyana",
        "author": "Philostratus",
        "category": ANCIENT,
        "translation": "F. C. Conybeare (Loeb, 1912)",
        "urls": {
            "full": "https://archive.org/download/PhilostratusLifeOfApolloniusOfTyanaConybeareLoebEnglishBooks18Combined/Philostratus,%20Life%20of%20Apollonius%20of%20Tyana%20(Conybeare%20Loeb)%20English%20books%201-8%20combined_djvu.txt",
        },
        "note": "Archive.org DjVu text. Conybeare translation. All 8 books.",
        "section_pattern": r"\b(\d+)\.\s",
    },

    "pausanias:description": {
        "title": "Description of Greece",
        "author": "Pausanias",
        "category": ANCIENT,
        "translation": "W. H. S. Jones and H. A. Ormerod (Loeb, 1918)",
        "urls": {
            "book6": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0160%3Abook%3D6",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            1: [r"they assert that the god attends their festival, the Thyia"],
        },
    },

    "athenaeus:deipnosophistae": {
        "title": "Deipnosophistae",
        "author": "Athenaeus",
        "category": ANCIENT,
        "translation": "C. B. Gulick (Loeb, 1927) / C. D. Yonge (1854)",
        "urls": {
            # LacusCurtius splits book 1 across lettered pages; 1c carries 24B-34E.
            "book1": "https://penelope.uchicago.edu/Thayer/e/roman/texts/athenaeus/1c*.html",
            "book6": "https://www.attalus.org/old/athenaeus6c.html",
            "book9": "https://archive.org/download/deipnosophistsor02atheuoft/deipnosophistsor02atheuoft_djvu.txt",
            "book12": "https://www.attalus.org/old/athenaeus12c.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            34: [r"three empty cauldrons", r"Theopompus of Chios relates"],
            "6.253d--f": [
                r"has given the very ithyphallic hymn",
                r"Behold the greatest of the gods and dearest",
            ],
            253: [r"^\s*\[253\]\s*$"],
            "9.392d": [r"restored\s+to\s+life\s+by\s+[Il]olaus,\s+who\s+brought\s+a\s+quail"],
            392: [r"restored\s+to\s+life\s+by\s+[Il]olaus,\s+who\s+brought\s+a\s+quail"],
            "12.549d": [r"styled Euergetes.*called Cacergetes"],
            549: [r"styled Euergetes.*called Cacergetes"],
        },
    },

    "paulus:sententiae": {
        "title": "Sententiae receptae Paulo tributae",
        "author": "Pseudo-Paulus",
        "category": ANCIENT,
        "translation": "Latin text (Wikisource)",
        "urls": {
            "book5": "https://la.wikisource.org/wiki/Sententiae_receptae_Paulo_tributae/5",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            1: [r"Auctores seditionis et tumultus"],
        },
        "note": "5.22.1 = Digest 48.19.38.2, where Justinian's compilers replace crux with furca.",
    },

    "codex:theodosianus": {
        "title": "Codex Theodosianus",
        "author": "Theodosius II",
        "category": ANCIENT,
        "translation": "Latin text (The Latin Library, Mommsen-Krueger edition)",
        "urls": {
            "book16": "https://www.thelatinlibrary.com/theodosius/theod16.shtml",
        },
        "section_pattern": r"CTh\.16\.\d+\.(\d+)",
        "passage_hints": {
            "16.1.2": [r"CTh\.16\.1\.2pr\."],
            "16.5.1": [r"CTh\.16\.5\.1\b"],
            "16.5.6": [r"CTh\.16\.5\.6pr\."],
        },
    },

    # --- Additional Philo ---

    "philo:legatio": {
        "title": "Legatio ad Gaium (Embassy to Gaius)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book40.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:contempl": {
        "title": "De Vita Contemplativa (On the Contemplative Life)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book34.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:vimoysis": {
        "title": "De Vita Moysis (Life of Moses)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "book1": "https://www.earlyjewishwritings.com/text/philo/book24.html",
            "book2": "https://www.earlyjewishwritings.com/text/philo/book25.html",
        },
        "headings": {
            "book1": "ON THE LIFE OF MOSES, I",
            "book2": "ON THE LIFE OF MOSES, II",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "gospelhebrews": {
        "title": "Gospel of the Hebrews (Fragments)",
        "author": "Anonymous",
        "category": PATRISTIC,
        "translation": "M. R. James, Apocryphal New Testament (1924) / Schneemelcher-Wilson",
        "urls": {
            "full": "https://www.earlychristianwritings.com/text/gospelhebrews-mrjames.html",
        },
        "note": "Fragments preserved in Jerome, Origen, Clement. ECW has James translation.",
        "section_pattern": r"(?:Fragment\s+\d+|\b(\d+)\.\s)",
    },

    # --- Philo of Alexandria (8 works) ---

    "philo:specleg": {
        "title": "De Specialibus Legibus (On the Special Laws)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "book1": "https://www.earlyjewishwritings.com/text/philo/book27.html",
            "book2": "https://www.earlyjewishwritings.com/text/philo/book28.html",
            "book3": "https://www.earlyjewishwritings.com/text/philo/book29.html",
            "book4": "https://www.earlyjewishwritings.com/text/philo/book30.html",
        },
        "headings": {
            "book1": "THE SPECIAL LAWS, I",
            "book2": "THE SPECIAL LAWS, II",
            "book3": "THE SPECIAL LAWS, III",
            "book4": "THE SPECIAL LAWS, IV",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:flaccum": {
        "title": "In Flaccum (Against Flaccus)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book36.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:opificio": {
        "title": "De Opificio Mundi (On the Creation)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book1.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:somniis": {
        "title": "De Somniis (On Dreams)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        # The site keeps both books on one page and numbers their sections 1.1 and 2.1 onward.
        "urls": {
            "book1": "https://www.earlyjewishwritings.com/text/philo/book21.html",
            "book2": "https://www.earlyjewishwritings.com/text/philo/book21.html",
        },
        "headings": {
            "book1": "ON DREAMS, THAT THEY ARE GOD-SENT",
            "book2": "ON DREAMS, THAT THEY ARE GOD-SENT",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:cherubim": {
        "title": "De Cherubim (On the Cherubim)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book5.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:sacrificiis": {
        "title": "De Sacrificiis Abelis et Caini (On the Sacrifices of Abel and Cain)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book6.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:confusione": {
        "title": "De Confusione Linguarum (On the Confusion of Tongues)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book15.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:migratione": {
        "title": "De Migratione Abrahami (On the Migration of Abraham)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book16.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:legall": {
        "title": "Legum Allegoriarum (Allegorical Interpretation of the Laws)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "book1": "https://www.earlyjewishwritings.com/text/philo/book2.html",
            "book2": "https://www.earlyjewishwritings.com/text/philo/book3.html",
            "book3": "https://www.earlyjewishwritings.com/text/philo/book4.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "philo:heres": {
        "title": "Quis Rerum Divinarum Heres Sit (Who Is the Heir of Divine Things?)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book17.html",
        },
        "headings": {
            "full": "WHO IS THE HEIR OF DIVINE THINGS",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "eutropius:breviarium": {
        "title": "Abridgment of Roman History (Breviarium ab urbe condita)",
        "author": "Eutropius",
        "category": ANCIENT,
        "translation": "John Selby Watson (George Bell and Sons, 1886)",
        "urls": {
            "full": "https://www.tertullian.org/fathers/eutropius_breviarium_2_text.htm",
        },
        # Watson numbers each book's chapters in Roman numerals ("IV. At this time
        # LICINIUS"), which the Arabic section patterns never match. Footnote 81
        # breaks 10.4 across lines, so the hint names the line holding the bridge.
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b([IVXLC]+)\.\s)",
        "passage_hints": {
            "10.4": [r"at the Milvian bridge, and made himself master of Italy"],
        },
    },

    "arrian:anabasis": {
        "title": "Anabasis of Alexander",
        "author": "Arrian",
        "category": ANCIENT,
        "translation": "E. J. Chinnock (1884)",
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/46976/pg46976.txt",
        },
        "section_pattern": r"(?:CHAPTER\s+[IVXLC]+|\b(\d+)\.\s)",
        "passage_hints": {
            "4.10.5--4.12.5": [r"CALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION", r"Alexander in regard to the ceremony of prostration"],
            "4.10--12": [r"CALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION", r"Alexander in regard to the ceremony of prostration"],
        },
    },

    "justin:epitome": {
        "title": "Epitome of the Philippic History of Pompeius Trogus",
        "author": "Justin",
        "category": ANCIENT,
        "translation": "John Selby Watson (1853)",
        "urls": {
            "book37": "https://www.attalus.org/translate/justin6.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            "37.2": [r"a comet blazed forth with such splendour, for seventy successive days"],
            "37.2.1--4": [r"a comet blazed forth with such splendour, for seventy successive days"],
        },
    },

    "ovid:metamorphoses": {
        "title": "Metamorphoses",
        "author": "Ovid",
        "category": ANCIENT,
        "translation": "Brookes More (1922)",
        "urls": {
            "book8": "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.02.0028%3Abook%3D8",
        },
        "section_pattern": r"\b(\d+)\b",
        "passage_hints": {
            "8.616--724": [r"BAUCIS AND PHILEMON", r"Philemon et Baucis"],
        },
    },

    "philo:agricultura": {
        "title": "De Agricultura (On Husbandry)",
        "author": "Philo of Alexandria",
        "category": ANCIENT,
        "translation": "C. D. Yonge (1854-1890)",
        "urls": {
            "full": "https://www.earlyjewishwritings.com/text/philo/book11.html",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            "50--52": [r"his own right reason, his first-born son, who is to receive the charge"],
            51: [r"his own right reason, his first-born son, who is to receive the charge"],
        },
    },

    "plutarch:adprincipem": {
        "title": "Ad principem ineruditum (To an Uneducated Ruler)",
        "author": "Plutarch",
        "category": ANCIENT,
        "translation": "Greek text (PerseusDL canonical-greekLit, Moralia 779d-782f)",
        "urls": {
            "full": "https://raw.githubusercontent.com/PerseusDL/canonical-greekLit/master/data/tlg0007/tlg116/tlg0007.tlg116.perseus-grc2.xml",
        },
        "section_pattern": r"\b(\d+[a-f]?)\b",
        "passage_hints": {
            "780c--f": [r"ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος"],
            "780e": [r"ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος"],
            780: [r"ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος"],
        },
    },

    "seneca:apocolocyntosis": {
        "title": "Apocolocyntosis",
        "author": "Lucius Annaeus Seneca",
        "category": ANCIENT,
        "translation": "W. H. D. Rouse (Loeb, 1913)",
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/10001/pg10001.txt",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            "1.1--3": [r"custodian of the Appian Way", r"Drusilla translated"],
            "1": [r"custodian of the Appian Way", r"Drusilla translated"],
        },
    },

    "aelian:varia": {
        "title": "Varia Historia (Historical Miscellany)",
        "author": "Claudius Aelianus",
        "category": ANCIENT,
        "translation": "Thomas Stanley (1665)",
        "urls": {
            "full": "https://archive.org/download/aelian-various-history/Aelian%20-%20Various%20History_djvu.txt",
        },
        "note": "Archive.org DjVu text of Thomas Stanley's 1665 translation. Book 2 ch. 20 records Antigonus calling royal rule 'a glorious Servitude'.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|CHAP\.\s*[IVXLC]+|\b(\d+)\.\s)",
        "passage_hints": {
            "2.20": [r"our Reign is but a glorious Servitude"],
        },
    },

    "cirb:bosporus": {
        "title": "Corpus Inscriptionum Regni Bosporani",
        "author": "V. V. Struve et al. (eds.)",
        "category": ANCIENT,
        "translation": "Greek text and English translation via Associations in the Greco-Roman World (Philip A. Harland)",
        "urls": {
            "cirb_1281": "https://philipharland.com/greco-roman-associations/dedication-frag-to-theos-hypsistos-by-the-adopted-brothers-210-227-ce/",
        },
        "note": "CIRB 1281 (IBosp 1281 = IGR I 918 = AGRW ID 7912), Tanais marble dedication (AD 210-227) to Theos Hypsistos by the adopted brothers who revere Theos Hypsistos.",
        "section_pattern": r"\b(\d+)\b",
        "passage_hints": {
            1281: [r"adopted brothers who revere", r"ἰσποιητοὶ\s*\{ἀ\}δελφο.*Ὕψιστον"],
            "CIRB 1281": [r"adopted brothers who revere", r"ἰσποιητοὶ\s*\{ἀ\}δελφο.*Ὕψιστον"],
        },
    },

    "dss:1qs": {
        "title": "Community Rule (1QS, Serekh ha-Yahad)",
        "author": "Qumran Community",
        "category": ANCIENT,
        "translation": "English translation via Intertextual Bible",
        "urls": {
            "full": "https://intertextual.bible/read/1qs",
        },
        "note": "Dead Sea Scrolls, Qumran Cave 1 (c. 100-75 BC). Columns 3-5 link covenant washings with purification by the spirit of holiness and truth.",
        "section_pattern": r"^\s*(\d+)\s*$",
        "passage_hints": {
            "3:4--9": [
                r"spirit of holiness,\s+which joins him to his truth",
                r"sprinkled with waters of cleansing",
            ],
            "4:20--21": [
                r"sprinkle on him a spirit of truth like waters of cleansing",
                r"purify him with a spirit of holiness from all wicked deeds",
            ],
            "5:13--14": [
                r"He shall not enter the water to touch the purity of the men of holiness",
            ],
        },
    },

    "ieph": {
        "title": "Die Inschriften von Ephesos",
        "author": "Hermann Wankel et al. (eds.)",
        "category": ANCIENT,
        "translation": "Greek text via Wilhelm Dittenberger, Sylloge Inscriptionum Graecarum, 3rd ed., Vol. 2 (1917), no. 760",
        "urls": {
            "syll3_vol2": "https://archive.org/download/syllogeinscripti02dittuoft/syllogeinscripti02dittuoft_djvu.txt",
        },
        "note": "Archive.org OCR text of Dittenberger, Syll.3 Vol. 2 (1917). No. 760 (= IEph 251 = CIG 2957) is the 48 BC Ephesus decree honoring Gaius Julius Caesar as god manifest and common savior of human life.",
        "section_pattern": r"^\s*(\d{1,4})\.\s",
        "passage_hints": {
            251: [
                r"760\.\s+C\.\s+Iulius\s+Caesar,\s+a\.\s+48\.\s+Ephesi",
                r"ϑεὸν\s+ἐπιφανῇ.*ἀνϑρωπίνου\s+βίου\s+σωτῆρα",
            ],
            "IEph 251": [
                r"760\.\s+C\.\s+Iulius\s+Caesar,\s+a\.\s+48\.\s+Ephesi",
                r"ϑεὸν\s+ἐπιφανῇ.*ἀνϑρωπίνου\s+βίου\s+σωτῆρα",
            ],
            760: [
                r"760\.\s+C\.\s+Iulius\s+Caesar,\s+a\.\s+48\.\s+Ephesi",
                r"ϑεὸν\s+ἐπιφανῇ.*ἀνϑρωπίνου\s+βίου\s+σωτῆρα",
            ],
        },
    },

    "ikpriene": {
        "title": "Inschriften von Priene",
        "author": "Friedrich Hiller von Gaertringen (ed.)",
        "category": ANCIENT,
        "translation": "Greek text with German commentary (1906)",
        "urls": {
            "full": "https://archive.org/download/inschriftenvonpr00hill/inschriftenvonpr00hill_djvu.txt",
        },
        "note": "Archive.org OCR text of Hiller von Gaertringen (1906). No. 157 (= IK 69 no. 153) is the Temple of Athena Polias architrave dedication to Augustus as son of god (theou huios); no. 158b (= IK 69 no. 155) is the Athena altar architrave.",
        "section_pattern": r"^\s*(\d{1,3})\.\s",
        "passage_hints": {
            153: [r"157\.\s+Inv\.\s+17\.\s+Zwei\s+Blöcke\s+eines\s+Außenarchitravs"],
            157: [r"157\.\s+Inv\.\s+17\.\s+Zwei\s+Blöcke\s+eines\s+Außenarchitravs"],
            "IK 69 153": [r"157\.\s+Inv\.\s+17\.\s+Zwei\s+Blöcke\s+eines\s+Außenarchitravs"],
            "IvPriene 157": [r"157\.\s+Inv\.\s+17\.\s+Zwei\s+Blöcke\s+eines\s+Außenarchitravs"],
            155: [r"158\.\s+\S+\.\s+65\.\s+Zwei\s+Bruchstücke.*Athenaaltar"],
            "158b": [r"158\.\s+\S+\.\s+65\.\s+Zwei\s+Bruchstücke.*Athenaaltar"],
            158: [r"158\.\s+\S+\.\s+65\.\s+Zwei\s+Bruchstücke.*Athenaaltar"],
            "IK 69 155": [r"158\.\s+\S+\.\s+65\.\s+Zwei\s+Bruchstücke.*Athenaaltar"],
            "IvPriene 158b": [r"158\.\s+\S+\.\s+65\.\s+Zwei\s+Bruchstücke.*Athenaaltar"],
        },
    },

    "meiggslewis:ghi": {
        "title": "A Selection of Greek Historical Inscriptions to the End of the Fifth Century B.C.",
        "author": "Russell Meiggs and David Lewis (eds.)",
        "category": ANCIENT,
        "translation": "Greek text via Otto Kern, Die Inschriften von Magnesia am Maeander (1900), no. 115a",
        "urls": {
            "imagnesia_115a": "https://archive.org/download/dieinschriftenvo00kern/dieinschriftenvo00kern_djvu.txt",
        },
        "note": "Archive.org OCR text of Otto Kern (1900), no. 115a (= ML 12 = Syll.3 22), Letter of Darius I to Gadatas from the second-century AD anta block at Magnesia on the Maeander, lines 1-29 including the rebuke and threat over Apollo's sacred gardeners (lines 18-29).",
        "section_pattern": r"\b(\d+[a-z]?)\b",
        "passage_hints": {
            12: [r"Βασιλεὺς\s+\[βα\]σιλέ-", r"φυτουργοὺς\s+γὰρ"],
            "ML 12": [r"Βασιλεὺς\s+\[βα\]σιλέ-", r"φυτουργοὺς\s+γὰρ"],
            "ML 12, lines 1--29": [r"Βασιλεὺς\s+\[βα\]σιλέ-", r"φυτουργοὺς\s+γὰρ"],
            "12, lines 18--29": [r"ὑπὲρ\s+θεῶν\s+μου\s+διάθε-", r"φυτουργοὺς\s+γὰρ"],
            "ML 12, lines 18--29": [r"ὑπὲρ\s+θεῶν\s+μου\s+διάθε-", r"φυτουργοὺς\s+γὰρ"],
            "115a": [r"Βασιλεὺς\s+\[βα\]σιλέ-", r"φυτουργοὺς\s+γὰρ"],
            115: [r"Βασιλεὺς\s+\[βα\]σιλέ-", r"φυτουργοὺς\s+γὰρ"],
        },
    },

    "mishnah": {
        "title": "The Mishnah",
        "author": "Rabbinic Sages",
        "category": ANCIENT,
        "translation": "Hebrew text and English translation via Sefaria",
        "urls": {
            "bekhorot": "https://www.sefaria.org/api/texts/Mishnah_Bekhorot.8.7?context=0",
            "sanhedrin": "https://www.sefaria.org/api/texts/Mishnah_Sanhedrin.6.5?context=0",
        },
        "note": "Single-passage Sefaria /api/texts/ JSON endpoints cleaned to plain English and Hebrew by download_sources.py (expand URLs before citing other mishnayot). Bekhorot 8:7 reckons sanctuary shekels in Tyrian silver; Sanhedrin 6:5 describes separate court graveyards for court-executed criminals.",
        "section_pattern": r"\b(\d+:\d+)\b",
        "passage_hints": {
            "Bekhorot 8:7": [r"using a Tyrian maneh", r"בְּמָנֶה צוֹרִי"],
            "Sanhedrin 6:5": [r"two graveyards were established", r"בְּקִבְרוֹת אֲבוֹתָיו"],
        },
    },

    "potter:oracle": {
        "title": "Oracle of the Potter",
        "author": "Anonymous (Ptolemaic Egypt)",
        "category": ANCIENT,
        "translation": "Ludwig Koenen (via attalus.org)",
        "urls": {
            "full": "https://www.attalus.org/egypt/potters_oracle.html",
        },
        "note": "P. Rainer G 19 813 (TM 63927), 2nd-century BC Greek prophetic text from Ptolemaic Egypt foretelling upheaval under the Girdle-wearers and restoration by a king born of the Sun and established by Isis.",
        "section_pattern": r"\[\s*(\d+)\s*\]",
        "passage_hints": {
            "P. Rainer G 19 813": [r"king the dispenser of good", r"established by the great goddess"],
            "P. Rainer 19 813": [r"king the dispenser of good", r"established by the great goddess"],
            "2.8": [r"king the dispenser of good", r"established by the great goddess"],
        },
    },

    "tosefta": {
        "title": "The Tosefta",
        "author": "Rabbinic Sages",
        "category": ANCIENT,
        "translation": "Hebrew text (with English translation where available) via Sefaria",
        "urls": {
            "ketubot": "https://www.sefaria.org/api/texts/Tosefta_Ketubot.12.14?context=0",
            "sanhedrin": "https://www.sefaria.org/api/texts/Tosefta_Sanhedrin.9.3?context=0",
        },
        "note": "Single-passage Sefaria /api/texts/ JSON endpoints cleaned to plain text by download_sources.py (expand URLs before citing other halakhot). Ketubot 12:14 (final halakhah) equates Torah silver with Tyrian/Jerusalem silver; Sanhedrin 9:3 (Vilna chunk covering Zuckermandel 9:8) states that even a king executed by the court is buried in court graveyards rather than ancestral tombs.",
        "section_pattern": r"\b(\d+:\d+)\b",
        "passage_hints": {
            "Ketubot 12": [r"Tyrian money is Yerushalmi money", r"זה כסף צורי"],
            "Ketubot 12:14": [r"Tyrian money is Yerushalmi money", r"זה כסף צורי"],
            "Sanhedrin 9:8": [r"לא היו קוברין אותו בקברי אבותיו", r"שני קברות היו מתוקנין"],
            "Sanhedrin 9:3": [r"לא היו קוברין אותו בקברי אבותיו", r"שני קברות היו מתוקנין"],
        },
    },

    # =========================================================================
    #  PATRISTIC SOURCES (Church Fathers & Early Christian Literature)
    # =========================================================================

    "clement:firstclement": {
        "title": "First Epistle of Clement to the Corinthians",
        "author": "Clement of Rome",
        "category": PATRISTIC,
        "translation": "Roberts-Donaldson (ANF Vol. 1, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/1010.htm",
        },
        "passage_hints": {
            "25:1--5": [r"^Chapter 25\."],
            "25:3--4": [r"it places them on the altar of the sun"],
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "irenaeus:advhaer": {
        "title": "Against Heresies (Adversus Haereses)",
        "author": "Irenaeus of Lyons",
        "category": PATRISTIC,
        "translation": "Roberts-Donaldson (ANF Vol. 1, 1885)",
        "urls": {
            "book1": "https://www.earlychristianwritings.com/text/irenaeus-book1.html",
            "book2": "https://www.earlychristianwritings.com/text/irenaeus-book2.html",
            "book3": "https://www.earlychristianwritings.com/text/irenaeus-book3.html",
            "book4": "https://www.earlychristianwritings.com/text/irenaeus-book4.html",
            "book5": "https://www.earlychristianwritings.com/text/irenaeus-book5.html",
        },
        "note": "Early Christian Writings. Same Roberts-Donaldson ANF translation. One page per book.",
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "tertullian:resurrection": {
        "title": "On the Resurrection of the Flesh",
        "author": "Tertullian",
        "category": PATRISTIC,
        "translation": "Peter Holmes (ANF Vol. 3, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0316.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "tertullian:marcionem": {
        "title": "Adversus Marcionem (Against Marcion)",
        "author": "Tertullian",
        "category": PATRISTIC,
        "translation": "Peter Holmes (ANF Vol. 3, 1885)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/03121.htm",
            "book2": "https://www.newadvent.org/fathers/03122.htm",
            "book3": "https://www.newadvent.org/fathers/03123.htm",
            "book4": "https://www.newadvent.org/fathers/03124.htm",
            "book5": "https://www.newadvent.org/fathers/03125.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "tertullian:apology": {
        "title": "Apology",
        "author": "Tertullian",
        "category": PATRISTIC,
        "translation": "S. Thelwall (ANF Vol. 3, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0301.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "tertullian:praxean": {
        "title": "Adversus Praxean (Against Praxeas)",
        "author": "Tertullian",
        "category": PATRISTIC,
        "translation": "Peter Holmes (ANF Vol. 3, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0317.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "tertullian:spectaculis": {
        "title": "De Spectaculis (On the Shows)",
        "author": "Tertullian",
        "category": PATRISTIC,
        "translation": "S. Thelwall (ANF Vol. 3, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0303.htm",
        },
        "note": "Chapter 8: the circus consecrated to the Sun, the obelisk set out for the Sun, de Aegypto superstitio est.",
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "tertullian:oratione": {
        "title": "De Oratione (On Prayer)",
        "author": "Tertullian",
        "category": PATRISTIC,
        "translation": "S. Thelwall (ANF Vol. 3, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0322.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "chrysostom:hommatt": {
        "title": "Homilies on the Gospel of Matthew",
        "author": "John Chrysostom",
        "category": PATRISTIC,
        "translation": "George Prevost, rev. M. B. Riddle (NPNF1 Vol. 10, 1888)",
        "urls": {
            "homily19": "https://www.newadvent.org/fathers/200119.htm",
        },
        "note": "Only Homily 19 (on Matthew 6, including the Lord's Prayer "
                "doxology) is registered; the full series is ninety homilies.",
        "section_pattern": r"(?:Homily\s+[IVXLC]+|\b(\d+)\.\s)",
    },

    "origen:contracels": {
        "title": "Contra Celsum (Against Celsus)",
        "author": "Origen of Alexandria",
        "category": PATRISTIC,
        "translation": "Frederick Crombie (ANF Vol. 4, 1885)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/04161.htm",
            "book2": "https://www.newadvent.org/fathers/04162.htm",
            "book3": "https://www.newadvent.org/fathers/04163.htm",
            "book4": "https://www.newadvent.org/fathers/04164.htm",
            "book5": "https://www.newadvent.org/fathers/04165.htm",
            "book6": "https://www.newadvent.org/fathers/04166.htm",
            "book7": "https://www.newadvent.org/fathers/04167.htm",
            "book8": "https://www.newadvent.org/fathers/04168.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "origen:principiis": {
        "title": "De Principiis (On First Principles)",
        "author": "Origen of Alexandria",
        "category": PATRISTIC,
        "translation": "Frederick Crombie (ANF Vol. 4, 1885)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/04121.htm",
            "book2": "https://www.newadvent.org/fathers/04122.htm",
            "book3": "https://www.newadvent.org/fathers/04123.htm",
            "book4": "https://www.newadvent.org/fathers/04124.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "eusebius:he": {
        "title": "Ecclesiastical History (Historia Ecclesiastica)",
        "author": "Eusebius of Caesarea",
        "category": PATRISTIC,
        "translation": "Arthur Cushman McGiffert (NPNF Ser. 2, Vol. 1, 1890)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/250101.htm",
            "book2": "https://www.newadvent.org/fathers/250102.htm",
            "book3": "https://www.newadvent.org/fathers/250103.htm",
            "book4": "https://www.newadvent.org/fathers/250104.htm",
            "book5": "https://www.newadvent.org/fathers/250105.htm",
            "book6": "https://www.newadvent.org/fathers/250106.htm",
            "book7": "https://www.newadvent.org/fathers/250107.htm",
            "book8": "https://www.newadvent.org/fathers/250108.htm",
            "book9": "https://www.newadvent.org/fathers/250109.htm",
            "book10": "https://www.newadvent.org/fathers/250110.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
        "passage_hints": {
            "3.11": [r"Chapter 11\. Symeon rules the Church of Jerusalem"],
        },
    },

    "eusebius:vita": {
        "title": "Life of Constantine (Vita Constantini)",
        "author": "Eusebius of Caesarea",
        "category": PATRISTIC,
        "translation": "Arthur Cushman McGiffert / Ernest Cushing Richardson (NPNF Ser. 2, Vol. 1, 1890)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/25021.htm",
            "book2": "https://www.newadvent.org/fathers/25022.htm",
            "book3": "https://www.newadvent.org/fathers/25023.htm",
            "book4": "https://www.newadvent.org/fathers/25024.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "eusebius:pe": {
        "title": "Praeparatio Evangelica (Preparation for the Gospel)",
        "author": "Eusebius of Caesarea",
        "category": PATRISTIC,
        "translation": "E. H. Gifford (1903)",
        "urls": {
            "book1": "https://www.tertullian.org/fathers/eusebius_pe_01_book1.htm",
            "book11": "https://www.tertullian.org/fathers/eusebius_pe_11_book11.htm",
        },
        "note": "Gifford 1903 translation on tertullian.org (public domain). Book 1 chapter 10 preserves Philo of Byblos on Phoenician theology (Kronos/Elus, 1.10.44); Book 11 chapter 18 preserves Numenius's On the Good fragments.",
        "passage_hints": {
            "1.10.44": [r"Anobret an only begotten son", r"arrayed his son in royal apparel"],
            "11.18": [r"free from all kinds of work and reigns as king", r"^\s*CHAPTER\s+XVIII\s*$"],
        },
        "section_pattern": r"(?:CHAPTER\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "hildesheim:trium": {
        "title": "The Three Kings of Cologne (Historia trium regum)",
        "author": "John of Hildesheim",
        "category": PATRISTIC,
        "translation": "Middle English translation, ed. Carl Horstmann (EETS O.S. 85, 1886)",
        "urls": {
            "full": "https://archive.org/download/threekingsofcolo00joanuoft/threekingsofcolo00joanuoft_djvu.txt",
        },
        "note": "Cambridge and Royal manuscripts printed in parallel; the Nazareth "
                "church closes chapter 35 (pp. 128-129).",
        "section_pattern": r"Capitulum\s+[xvjl]+",
        "passage_hints": {
            35: [r"fayre\s+Cytee\s+of\s+Nazareth"],
        },
    },

    "clement:stromata": {
        "title": "Stromata (Miscellanies)",
        "author": "Clement of Alexandria",
        "category": PATRISTIC,
        "translation": "William Wilson (ANF Vol. 2, 1885)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/02101.htm",
            "book2": "https://www.newadvent.org/fathers/02102.htm",
            "book3": "https://www.newadvent.org/fathers/02103.htm",
            "book4": "https://www.newadvent.org/fathers/02104.htm",
            "book5": "https://www.newadvent.org/fathers/02105.htm",
            "book6": "https://www.newadvent.org/fathers/02106.htm",
            "book7": "https://www.newadvent.org/fathers/02107.htm",
            "book8": "https://www.newadvent.org/fathers/02108.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "clement:exhortation": {
        "title": "Exhortation to the Greeks (Protrepticus)",
        "author": "Clement of Alexandria",
        "category": PATRISTIC,
        "translation": "William Wilson (ANF Vol. 2, 1885)",
        "urls": {
            "chapter1": "https://www.newadvent.org/fathers/020801.htm",
            "chapter2": "https://www.newadvent.org/fathers/020802.htm",
            "chapter3": "https://www.newadvent.org/fathers/020803.htm",
            "chapter4": "https://www.newadvent.org/fathers/020804.htm",
            "chapter5": "https://www.newadvent.org/fathers/020805.htm",
            "chapter6": "https://www.newadvent.org/fathers/020806.htm",
            "chapter7": "https://www.newadvent.org/fathers/020807.htm",
            "chapter8": "https://www.newadvent.org/fathers/020808.htm",
            "chapter9": "https://www.newadvent.org/fathers/020809.htm",
            "chapter10": "https://www.newadvent.org/fathers/020810.htm",
            "chapter11": "https://www.newadvent.org/fathers/020811.htm",
            "chapter12": "https://www.newadvent.org/fathers/020812.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "athanasius:deincarnatione": {
        "title": "On the Incarnation of the Word (De Incarnatione Verbi)",
        "author": "Athanasius of Alexandria",
        "category": PATRISTIC,
        "translation": "Archibald Robertson (NPNF Ser. 2, Vol. 4, 1892)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/2802.htm",
        },
        "section_pattern": r"(?:\b(\d+)\.\s)",
    },

    "augustine:civdei": {
        "title": "The City of God (De Civitate Dei)",
        "author": "Augustine of Hippo",
        "category": PATRISTIC,
        "translation": "Marcus Dods (NPNF Ser. 1, Vol. 2, 1887)",
        "urls": {
            f"book{i}": f"https://www.newadvent.org/fathers/1201{i:02d}.htm"
            for i in range(1, 23)
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "augustine:consensu": {
        "title": "De Consensu Evangelistarum (On the Harmony of the Evangelists)",
        "author": "Augustine of Hippo",
        "category": PATRISTIC,
        "translation": "S. D. F. Salmond (NPNF Ser. 1, Vol. 6, 1888)",
        "urls": {
            "index": "https://www.newadvent.org/fathers/1602.htm",
        },
        "note": "New Advent splits this by chapter (e.g. 1602101.htm = Book I Ch. 1). Index page has full TOC.",
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "justinmartyr:apology": {
        "title": "First Apology",
        "author": "Justin Martyr",
        "category": PATRISTIC,
        "translation": "Marcus Dods and George Reith (ANF Vol. 1, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0126.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "justinmartyr:secondapology": {
        "title": "Second Apology",
        "author": "Justin Martyr",
        "category": PATRISTIC,
        "translation": "Marcus Dods and George Reith (ANF Vol. 1, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0127.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "justinmartyr:trypho": {
        "title": "Dialogue with Trypho",
        "author": "Justin Martyr",
        "category": PATRISTIC,
        "translation": "Marcus Dods and George Reith (ANF Vol. 1, 1885)",
        "urls": {
            "chapters1_9": "https://www.newadvent.org/fathers/01281.htm",
            "chapters48_54": "https://www.newadvent.org/fathers/01284.htm",
            "chapters55_68": "https://www.newadvent.org/fathers/01285.htm",
            "chapters69_88": "https://www.newadvent.org/fathers/01286.htm",
            "full": "https://www.newadvent.org/fathers/01287.htm",
        },
        "first_and_last_paragraph_by_page": {
            "chapters1_9": (1, 9),
            "chapters48_54": (48, 54),
            "chapters55_68": (55, 68),
            "chapters69_88": (69, 88),
            "full": (89, 108),
        },
        "note": "Chapters 1-9 (philosophical schooling, Ch. 2-8), 48-88 (Elijah precursor, Ch. 49; Septuagint and Isaiah 7:14, Ch. 71-73), and 89-108 (Mary-Eve typology, Ch. 100).",
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "ignatius:letters": {
        "title": "Letters of Ignatius",
        "author": "Ignatius of Antioch",
        "category": PATRISTIC,
        "translation": "Roberts-Donaldson (ANF Vol. 1, 1885)",
        "urls": {
            "ephesians": "https://www.newadvent.org/fathers/0104.htm",
            "magnesians": "https://www.newadvent.org/fathers/0105.htm",
            "trallians": "https://www.newadvent.org/fathers/0106.htm",
            "romans": "https://www.newadvent.org/fathers/0107.htm",
            "philadelphians": "https://www.newadvent.org/fathers/0108.htm",
            "smyrnaeans": "https://www.newadvent.org/fathers/0109.htm",
            "polycarp": "https://www.newadvent.org/fathers/0110.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "polycarp:philippians": {
        "title": "Letter to the Philippians",
        "author": "Polycarp of Smyrna",
        "category": PATRISTIC,
        "translation": "Roberts-Donaldson (ANF Vol. 1, 1885)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0136.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "didache": {
        "title": "Didache (Teaching of the Twelve Apostles)",
        "author": "Anonymous",
        "category": PATRISTIC,
        "translation": "Roberts-Donaldson (ANF Vol. 7, 1886)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0714.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "shepherd:hermas": {
        "title": "The Shepherd of Hermas",
        "author": "Hermas",
        "category": PATRISTIC,
        "translation": "Roberts-Donaldson (ANF Vol. 2, 1885)",
        "urls": {
            "full": "https://www.earlychristianwritings.com/text/shepherd.html",
        },
        "alt_urls": {
            "visions": "https://www.newadvent.org/fathers/02011.htm",
            "mandates": "https://www.newadvent.org/fathers/02012.htm",
            "similitudes": "https://www.newadvent.org/fathers/02013.htm",
        },
        "note": "Full text on earlychristianwritings.com (Visions + Mandates + Similitudes). New Advent has separate pages but rate-limits.",
        "section_pattern": r"(?:Vision\s+\d+|Mandate\s+\d+|Similitude\s+\d+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "protoevangelium": {
        "title": "Protoevangelium of James",
        "author": "Anonymous",
        "category": PATRISTIC,
        "translation": "Roberts-Donaldson (ANF Vol. 8, 1886)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0847.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "epiphanius:panarion": {
        "title": "Panarion (Adversus Haereses)",
        "author": "Epiphanius of Salamis",
        "category": PATRISTIC,
        "translation": "Frank Williams (Brill, 1987/2009); Greek: Karl Holl (GCS, 1915/1922/1933)",
        "urls": {
            "full": "https://gnosis.study/library/%D0%9A%D1%80%D0%B8%D1%82%D0%B8%D0%BA%D0%B0/ENG/Epiphanius%20of%20Salamis%20-%20The%20Panarion,%20Book%20I%20(Sects%201-46).pdf",
            "book51": "https://archive.org/download/epiphanius-panarion-and-ancoratus-greek-critical-edition-3-vols-in-1-holl-1915-1922-1933/Epiphanius%2C%20Panarion%20and%20Ancoratus%2C%20Greek%20critical%20edition%203%20vols%20in%201%20%28Holl%201915%2C%201922%2C%201933%29_djvu.txt",
        },
        "note": "Williams/Brill 2009 2nd edition, Book I (Sects 1-46). Section 42 = Marcion. "
                "PDF from gnosis.study, extracted to text via pymupdf. "
                "book51 = public-domain Holl Greek critical edition (all three GCS volumes, OCR), "
                "covering haer. 47-80 absent from the Williams Book I file; named book51 so the "
                "book-priority locator searches it first for 51.x citations (Koreion passage 51.22 "
                "confirmed present at the line beginning 'τῇ ὥρᾳ σήμερον ἡ Κόρη').",
        "section_pattern": r"(?:Heresy\s+\d+|\b(\d+)\.\s)",
        "passage_hints": {
            22: [
                r"Κόρη\s*\(τουτέστιν\s*ἡ\s*παρθένος",
                r"ἐν\s*τῷ\s*Κορείῳ",
                r"ἐγέννησε\s*τ.ν\s*.ἰῶνα",
            ],
        },
    },

    "epiphanius:mensuris": {
        "title": "De Mensuris et Ponderibus (On Weights and Measures)",
        "author": "Epiphanius of Salamis",
        "category": PATRISTIC,
        "translation": "James Elmer Dean (1935)",
        "urls": {
            "full": "https://www.tertullian.org/fathers/epiphanius_weights_03_text.htm",
        },
        "note": "Dean (1935) translation on tertullian.org. Section 14 confirmed present.",
        "section_pattern": r"§\s*(\d+)",
    },

    "lactantius:phoenix": {
        "title": "De Ave Phoenice (The Phoenix)",
        "author": "Lactantius",
        "category": PATRISTIC,
        "translation": "William Fletcher (ANF Vol. 7, 1886)",
        "urls": {
            "latin": "https://www.thelatinlibrary.com/ave.phoen.html",
            "english": "https://www.ewtn.com/catholicism/library/phoenix-de-ave-phoenice-11464",
        },
        "section_pattern": r"\b(\d+)\.\s",
    },

    "lactantius:institutes": {
        "title": "Divinae Institutiones (Divine Institutes)",
        "author": "Lactantius",
        "category": PATRISTIC,
        "translation": "William Fletcher (ANF Vol. 7, 1886)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/07011.htm",
            "book2": "https://www.newadvent.org/fathers/07012.htm",
            "book3": "https://www.newadvent.org/fathers/07013.htm",
            "book4": "https://www.newadvent.org/fathers/07014.htm",
            "book5": "https://www.newadvent.org/fathers/07015.htm",
            "book6": "https://www.newadvent.org/fathers/07016.htm",
            "book7": "https://www.newadvent.org/fathers/07017.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "lactantius:mortibus": {
        "title": "De Mortibus Persecutorum (Of the Manner in Which the Persecutors Died)",
        "author": "Lactantius",
        "category": PATRISTIC,
        "translation": "William Fletcher (ANF Vol. 7, 1886)",
        "urls": {
            "english": "https://www.newadvent.org/fathers/0705.htm",
            "latin": "https://www.thelatinlibrary.com/lactantius/demort.shtml",
        },
        # Fletcher's text numbers chapters only ("Chapter 44."), so a bare 44.5
        # would land on Chapter 5; the dream and the shields of 44.5--6 are
        # located by the dream's opening words in Fletcher and in the Latin.
        "passage_hints": {
            "44.5--6": [
                r"Constantine was directed in a",
                r"Commonitus est in quiete Constantinus",
            ],
        },
        "section_pattern": r"(?:Chapter\s+\d+|\[(\d+)\])",
    },

    "sulpicius:chronica": {
        "title": "Chronica (Sacred History)",
        "author": "Sulpicius Severus",
        "category": PATRISTIC,
        "translation": "Alexander Roberts (NPNF Ser. 2, Vol. 11, 1894)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/35051.htm",
            "book2": "https://www.newadvent.org/fathers/35052.htm",
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "victorinus:apocalypse": {
        "title": "Commentary on the Apocalypse",
        "author": "Victorinus of Pettau",
        "category": PATRISTIC,
        "translation": "Robert Ernest Wallis (ANF Vol. 7, 1886)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0712.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "cyprian:lapsed": {
        "title": "De Lapsis (On the Lapsed)",
        "author": "Cyprian of Carthage",
        "category": PATRISTIC,
        "translation": "Robert Ernest Wallis (ANF Vol. 5, 1886)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/050703.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "cyprian:oratione": {
        "title": "De Dominica Oratione (On the Lord's Prayer)",
        "author": "Cyprian of Carthage",
        "category": PATRISTIC,
        "translation": "Robert Ernest Wallis (ANF Vol. 5, 1886)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/050704.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "basil:holyspirit": {
        "title": "De Spiritu Sancto (On the Holy Spirit)",
        "author": "Basil of Caesarea",
        "category": PATRISTIC,
        "translation": "Blomfield Jackson (NPNF Ser. 2, Vol. 8, 1895)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/3203.htm",
        },
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
        "passage_hints": {
            "27.66": [r"^66\.\s+Of the beliefs and practices"],
        },
    },

    "cyril:procatechesis": {
        "title": "Procatechesis (Prologue to the Catechetical Lectures)",
        "author": "Cyril of Jerusalem",
        "category": PATRISTIC,
        "translation": "Edwin Hamilton Gifford (NPNF Ser. 2, Vol. 7, 1894)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/310100.htm",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            "12": [r"^12\.\s+When, therefore, the Lecture"],
        },
    },

    # --- Additional Patristic & Apocryphal Sources ---

    "barnabas:epistle": {
        "title": "Epistle of Barnabas",
        "author": "Pseudo-Barnabas",
        "category": PATRISTIC,
        "translation": "J. B. Lightfoot (1891)",
        "urls": {
            "full": "https://www.earlychristianwritings.com/text/barnabas-lightfoot.html",
        },
        "section_pattern": r"Barnabas\s+(\d+:\d+)",
    },

    "socrates:he": {
        "title": "Ecclesiastical History",
        "author": "Socrates Scholasticus",
        "category": PATRISTIC,
        "translation": "A. C. Zenos (NPNF Ser. 2, Vol. 2, 1890)",
        "urls": {
            "full": "https://archive.org/download/selectlibraryofn02scha/selectlibraryofn02scha_djvu.txt",
        },
        "note": "Archive.org DjVu text of NPNF Ser. 2, Vol. 2. Contains Socrates + Sozomen.",
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "hippolytus:daniel": {
        "title": "Commentary on Daniel",
        "author": "Hippolytus of Rome",
        "category": PATRISTIC,
        "translation": "S. D. F. Salmond (ANF Vol. 5, 1886)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/0520.htm",
        },
        "note": "ANF has fragments/scholia on Daniel. Full commentary only in T. C. Schmidt (2017, copyrighted).",
        "section_pattern": r"(?:Chapter\s+\d+|\b(\d+)\.\s)",
    },

    "hippolytus:refutatio": {
        "title": "Refutation of All Heresies (Refutatio Omnium Haeresium)",
        "author": "Hippolytus of Rome",
        "category": PATRISTIC,
        "translation": "J. H. MacMahon (ANF Vol. 5, 1886)",
        "urls": {
            "book7": "https://www.newadvent.org/fathers/050107.htm",
            "book9": "https://www.newadvent.org/fathers/050109.htm",
        },
        "note": "Greek 7.22 (Basilides quoting John 1:9) is ANF Book VII, chapter 10. "
                "Greek 9.9 (Heraclitus fragments B1, B50) is ANF Book IX, chapter 4; "
                "ANF renders logos as 'Reason'.",
        "section_pattern": r"Chapter\s+(\d+)",
        "passage_hints": {
            9: [r"which always exists"],
            22: [r"which lights every man that comes into the world"],
        },
    },

    "gospelpeter": {
        "title": "Gospel of Peter (Fragment)",
        "author": "Anonymous",
        "category": PATRISTIC,
        "translation": "M. R. James, Apocryphal New Testament (1924)",
        "urls": {
            "full": "https://www.earlychristianwritings.com/text/gospelpeter-mrjames.html",
        },
        "note": "Akhmim fragment. Passion and resurrection narrative.",
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            24: [r"Garden of Joseph"],
        },
    },

    "actascillitanorum": {
        "title": "Acts of the Scillitan Martyrs",
        "author": "Anonymous",
        "category": PATRISTIC,
        "translation": "J. A. Robinson (1891)",
        "urls": {
            "full": "https://www.earlychristianwritings.com/text/scillitan.html",
        },
        "note": "Earliest dated document of the Latin church (180 AD).",
        "section_pattern": r"\b(\d+)\.\s",
    },

    "fourezdras": {
        "title": "4 Ezra (2 Esdras)",
        "author": "Anonymous",
        "category": PATRISTIC,
        "translation": "KJV Apocrypha / R. H. Charles (1913)",
        "urls": {
            "full": "https://www.pseudepigrapha.com/apocrypha_ot/2esdr.htm",
        },
        "note": "Jewish apocalypse, late 1st century AD. Pseudepigrapha.com.",
        "section_pattern": r"\b(\d+)\.\s",
    },

    "sibyllineoracles": {
        "title": "Sibylline Oracles",
        "author": "Various (Jewish and Christian)",
        "category": PATRISTIC,
        "translation": "Milton S. Terry (1890)",
        "urls": {
            "full": "https://archive.org/download/sibyllineoracle00terrgoog/sibyllineoracle00terrgoog_djvu.txt",
        },
        "note": "Archive.org DjVu text. Terry verse translation. All 14 books.",
        "section_pattern": r"(?:BOOK\s+[IVXLC]+|\b(\d+)\b)",
    },

    "ezekieldramatist:exagoge": {
        "title": "Exagoge (Exodus drama fragments)",
        "author": "Ezekiel the Tragedian",
        "category": ANCIENT,
        "translation": "E. H. Gifford (1903), via Eusebius Praeparatio Evangelica 9.28-29",
        "urls": {
            "full": "https://www.tertullian.org/fathers/eusebius_pe_09_book9.htm",
        },
        "note": "2nd century BC Jewish-Greek tragedy. Fragments preserved in Eusebius PE 9.28-29. "
                "Gifford 1903 translation (public domain).",
        "section_pattern": r"\b(\d+)\b",
    },

    # --- Patristic sources with no free online translation ---

    "origen:homezek": {
        "title": "Homilies on Ezekiel",
        "author": "Origen of Alexandria",
        "category": PATRISTIC,
        "translation": "Mischa Hooker / Roger Pearse (2014, freely shared)",
        "urls": {
            "full": "https://archive.org/download/OrigenHomiliesOnEzekielEdHooker2014/Origen-Homilies_on_Ezekiel-ed_Hooker-2014_djvu.txt",
        },
        "note": "Hooker/Pearse 2014 edition, 'enjoy, copy, circulate'. Archive.org DjVu text.",
    },

    "origen:homluke": {
        "title": "Homilies on Luke",
        "author": "Origen of Alexandria",
        "category": PATRISTIC,
        "translation": "Joseph T. Lienhard (FC 94, 1996)",
        "urls": {
            "full": "https://archive.org/download/the-fathers-of-the-church-a-new-translation-147-volumes/"
                    "The%20Fathers%20of%20the%20Church%2C%20A%20New%20Translation%2C%20Volume%20094%20"
                    "Homilies%20on%20Luke%20-%20Fragments%20on%20Luke%20-%20Origen_djvu.txt",
        },
        "note": "FC vol. 94. Archive.org community collection DjVu text (freely downloadable).",
    },

    "jerome:matthew": {
        "title": "Commentary on Matthew",
        "author": "Jerome (Hieronymus)",
        "category": PATRISTIC,
        "translation": "Thomas P. Scheck (FC 117, 2008)",
        "urls": {
            "full": "https://archive.org/download/commentary-on-matthew-st-jerome/Commentary%20on%20Matthew%20-%20St%20Jerome_djvu.txt",
        },
        "note": "Archive.org community text upload (freely downloadable). Scheck/CUA Press 2008.",
    },

    "jerome:epistulae": {
        "title": "Epistulae (Letters)",
        "author": "Jerome (Hieronymus)",
        "category": PATRISTIC,
        "translation": "W. H. Fremantle (NPNF2 6, 1893)",
        "urls": {
            "letter127": "https://www.newadvent.org/fathers/3001127.htm",
        },
        "section_pattern": r"^(\d+)\.\s",
        "passage_hints": {
            5: [r"tower", r"earnestness"],
        },
        "note": "Letter 127 to Principia (412 AD), on Marcella; the Latin is Hilberg's CSEL 56. Chapter 2 cites 127.5 for the reading of Magdalene as a title (turritae nomen accepit).",
    },

    "liberpontificalis": {
        "title": "Liber Pontificalis (Book of the Popes)",
        "author": "Various",
        "category": PATRISTIC,
        "translation": "Louise Ropes Loomis (Columbia UP, 1916)",
        "urls": {
            "full": "https://archive.org/download/bookofpopesliber00loom/bookofpopesliber00loom_djvu.txt",
        },
        "note": "Public domain. Loomis 1916 translation covers through Gregory I (590-604 CE).",
    },

    "excerpta:barbari": {
        "title": "Excerpta Latina Barbari",
        "author": "Unknown Alexandrian chronicler",
        "category": PATRISTIC,
        "translation": "Andrew Smith (attalus.org)",
        "urls": {
            "full": "https://www.attalus.org/translate/barbari.html",
        },
        "passage_hints": {
            86: [r"Bithisarea,?\s+Melichior\s+and\s+Gathaspa"],
        },
        "note": (
            "Public domain. Latin translation of a lost Greek chronicle composed by an "
            "Alexandrian Christian in the sixth century. Section 52A/86 carries the earliest "
            "literary attestation of the Magi's names: Bithisarea, Melichior, Gathaspa."
        ),
    },

    "pseudobede:excerpta": {
        "title": "Excerpta et Collectanea (Pseudo-Bede)",
        "author": "Pseudo-Bede",
        "category": PATRISTIC,
        "translation": "Latin text, Migne PL 94",
        "urls": {
            "pl94": "https://archive.org/download/patrologiaecurs94unkngoog/patrologiaecurs94unkngoog_djvu.txt",
        },
        "note": (
            "Public domain. Transmitted among Bede's works but not by him. Describes each "
            "Magus's age, complexion, dress, and gift; assigns the gold to Melchior and the "
            "frankincense to Caspar."
        ),
    },

    "cyprian:epistles": {
        "title": "Epistles",
        "author": "Cyprian of Carthage",
        "category": PATRISTIC,
        "translation": "Ernest Wallis (ANF Vol. 5, 1886)",
        "urls": {
            "ep67": "https://www.newadvent.org/fathers/050667.htm",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            67: [r"Concerning Basilides and Martial"],
            "67.4--5": [r"presence of the people", r"Concerning Basilides and Martial"],
        },
    },

    "gospelthomas": {
        "title": "Gospel of Thomas",
        "author": "Anonymous",
        "category": PATRISTIC,
        "translation": "Thomas O. Lambdin",
        "urls": {
            "full": "https://www.earlychristianwritings.com/text/thomas-lambdin.html",
        },
        "section_pattern": r"\((\d+)\)",
        "passage_hints": {
            12: [r"you are to go to James the righteous"],
        },
    },

    "gregorynazianzus:orations": {
        "title": "Orations",
        "author": "Gregory of Nazianzus",
        "category": PATRISTIC,
        "translation": "Charles Gordon Browne and James Edward Swallow (NPNF II Vol. 7, 1894)",
        "urls": {
            "oration18": "https://www.newadvent.org/fathers/310218.htm",
        },
        "section_pattern": r"\b(\d+)\.\s",
        "passage_hints": {
            "18.5": [r"These lowly men call themselves Hypsistarii"],
        },
    },

    "nicaea325:canons": {
        "title": "Canons of the First Ecumenical Council (325 AD)",
        "author": "First Council of Nicaea",
        "category": PATRISTIC,
        "translation": "Henry R. Percival (NPNF II Vol. 14, 1900)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/3801.htm",
        },
        "section_pattern": r"Canon\s+(\d+)",
        "passage_hints": {
            4: [r"It is by all means proper that a"],
            6: [r"Let the ancient customs in"],
        },
    },

    "tertullian:baptismo": {
        "title": "De Baptismo (On Baptism)",
        "author": "Tertullian",
        "category": PATRISTIC,
        "translation": "S. Thelwall (ANF Vol. 3, 1885)",
        "urls": {
            "full": "https://www.earlychristianwritings.com/text/tertullian21.html",
        },
        "section_pattern": r"Chapter\s+(\d+)",
        "passage_hints": {
            17: [r"claim Thecla's example as a licence"],
        },
    },

    "pseudokodinos:offices": {
        "title": "De Officialibus Palatii Constantinopolitani",
        "author": "pseudo-Kodinos",
        "category": ANCIENT,
        "translation": "Greek text with Latin, ed. Immanuel Bekker (CSHB, Bonn, 1839)",
        "urls": {
            "bonn": "https://archive.org/download/deofficialibusp01bekkgoog/deofficialibusp01bekkgoog_djvu.txt",
        },
        "note": (
            "Public domain. Fourteenth-century Byzantine court manual; its coronation "
            "protocol has the patriarch anoint the new emperor's head with myron. OCR of "
            "the 1839 Greek type is rough; use the scan itself for semantic review."
        ),
    },

    # =========================================================================
    #  MODERN SCHOLARSHIP — Instructions only (copyrighted)
    # =========================================================================

    "stefanski:coptic-ostraca": {
        "title": "Coptic Ostraca from Medinet Habu",
        "author": "Elizabeth Stefanski and Miriam Lichtheim",
        "category": MODERN,
        "year": 1952,
        "publisher": "University of Chicago Press",
        "obtain": (
            "Oriental Institute Publications vol. 71. Free PDF from the ISAC/Oriental Institute "
            "publications catalogue, or academic libraries. The Magi ostracon (gold to Bathezora, "
            "frankincense to Melchior, myrrh to Thaddias) is at p. 7."
        ),
    },

    "ordo:petrini": {
        "title": "Rito per l'Inizio del Ministero Petrino del Vescovo di Roma",
        "author": "Office of the Liturgical Celebrations of the Supreme Pontiff",
        "category": MODERN,
        "year": 2025,
        "publisher": "Typis Vaticanis",
        "obtain": (
            "Freely published rite booklet for the inauguration Mass of 18 May 2025 at "
            "https://www.vatican.va/news_services/liturgy/2025/documents/"
            "ucepo-pubblicazioni_inizio-ministero-petrino_it.html . The conferral of the "
            "Fisherman's Ring and the incensations appear in the order of celebration."
        ),
    },

    "royal:chrism2023": {
        "title": "The Consecration of the Coronation Oil",
        "author": "The Royal Household",
        "category": MODERN,
        "year": 2023,
        "publisher": "royal.uk",
        "obtain": (
            "Official announcement of 3 March 2023 at "
            "https://www.royal.uk/news-and-activity/2023-03-03/"
            "the-consecration-of-the-coronation-oil . Names the oil 'Chrism oil' and "
            "records its consecration at the Church of the Holy Sepulchre in Jerusalem by "
            "Patriarch Theophilos III and Archbishop Hosam Naoum."
        ),
    },

    "dai:baalbek-quarry-2014": {
        "title": "Libanesisch-deutsches Forscherteam entdeckt weltweit größten antiken Steinblock in Baalbek",
        "author": "Deutsches Archäologisches Institut",
        "category": MODERN,
        "year": 2014,
        "publisher": "Informationsdienst Wissenschaft (idw), press release of 21 November 2014",
        "obtain": (
            "Press release of 21 November 2014, in German, free to read at "
            "https://idw-online.de/de/news614672 ."
        ),
        "urls": {
            "full": "https://idw-online.de/de/news614672",
        },
        "note": (
            "The institute's report, in German, of its summer 2014 excavation in the Baalbek quarry: "
            "the Hajjar al-Hibla (Stone of the Pregnant Woman) calculated at just under 1,000 tonnes, "
            "and the block found beside and beneath it at about 1,650 tonnes, the largest stone block "
            "known from antiquity. It does not name the Trilithon."
        ),
    },

    "hoelscher:chephren": {
        "title": "Das Grabdenkmal des Königs Chephren",
        "author": "Uvo Hölscher",
        "category": MODERN,
        "year": 1912,
        "publisher": "J. C. Hinrichs, Leipzig (Veröffentlichungen der Ernst von Sieglin Expedition in Ägypten 1)",
        "obtain": (
            "Scan of the whole volume, in German, free to read at "
            "https://gizapyramids.org/static/pdf%20library/holscher_grabdkml_chephren.pdf . "
            "Printed page 52 is page 63 of the file."
        ),
        "urls": {
            "full": "https://gizapyramids.org/static/pdf%20library/holscher_grabdkml_chephren.pdf",
        },
        "passage_hints": {
            52: [r"wesentlich schwerer, z\. B\. einer"],
        },
        "note": (
            "The excavator's report on the temples of Khafre's pyramid at Giza. Page 52 gives one stone in the "
            "core walls of the mortuary temple at least 170 cubic meters and at least 425,000 kg."
        ),
    },

    "volney:voyage": {
        "title": "Voyage en Égypte et en Syrie, pendant les années 1783, 1784 et 1785",
        "author": "Constantin-François Volney",
        "category": MODERN,
        "year": 1825,
        "publisher": "Parmantier and Froment, Paris (first published in 1787), volume 2",
        "obtain": (
            "Text of the 1825 volume, in French, free to read at "
            "https://www.gutenberg.org/ebooks/46469 . The HTML version marks the printed pages."
        ),
        "urls": {
            "full": "https://www.gutenberg.org/cache/epub/46469/pg46469.txt",
        },
        "passage_hints": {
            122: [r"Son culte existait à Balbek"],
        },
        "note": (
            "A traveler's account of Syria in the 1780s. Page 122 says that the temples at Baalbek were the sun's, "
            "that its cult existed there from the highest antiquity, and that the town's name means the city of Bal, "
            "the sun. Pages 121 and 123 put the standing temple in the second century CE, which the mason's date of "
            "60 CE in magli:baalbek corrects."
        ),
    },

    "alouf:baalbek": {
        "title": "History of Baalbek",
        "author": "Michel M. Alouf",
        "category": MODERN,
        "year": 1905,
        "publisher": "Imprimerie des Belles-Lettres, Beirut (seventh edition)",
        "obtain": (
            "Scan and text of the seventh edition, in English, free to read at "
            "https://archive.org/details/historybaalbek00alou . Printed pages 113 and 114 are leaves 131 and 132 "
            "of the scan."
        ),
        "urls": {
            "full": "https://archive.org/download/historybaalbek00alou/historybaalbek00alou_djvu.txt",
        },
        "passage_hints": {
            "113--114": [r"each block having a volume of"],
        },
        "note": (
            "A guide to the ruins by a man of the town. Page 113 gives each of the three great stones of the "
            "platform about 720 tons, and pages 113 and 114 say that they are so carefully joined that it would be "
            "almost impossible to put a needle between them."
        ),
    },

    "stocks:experiments": {
        "title": "Experiments in Egyptian Archaeology: Stoneworking Technology in Ancient Egypt",
        "author": "Denys A. Stocks",
        "category": MODERN,
        "year": 2003,
        "publisher": "Routledge, London",
        "obtain": (
            "Under copyright. The publisher shows the opening of chapter 7, \"Master masonry fitters\", free to read at "
            "https://www.taylorfrancis.com/books/9780203430231/chapters/10.4324/9780203430231-21 . "
            "It is on printed page 179, where a search inside the book on Google Books finds the sentence cited."
        ),
        "note": (
            "Tests with copies of the tools how the Egyptians worked stone. Page 179 says that the way in which the "
            "masons made truly flat surfaces on stone blocks \"has never fully been understood\"."
        ),
    },

    "magli:baalbek": {
        "title": "Archaeoastronomy and the chronology of the Temple of Jupiter at Baalbek",
        "author": "Giulio Magli",
        "category": MODERN,
        "year": 2016,
        "publisher": "arXiv 1606.05888",
        "obtain": "Preprint, free to read at https://arxiv.org/abs/1606.05888 . Pages are those of the file.",
        "urls": {
            "full": "https://arxiv.org/pdf/1606.05888.pdf",
        },
        "note": (
            "Page 1 gives the largest blocks of the podium about 4 by 4 by 20 meters. Page 2 dates the first podium "
            "to about 15 BCE by its likeness to Herod's buildings, reports the usual date of the temple as "
            "40-60 CE, and gives the date that a mason left on top of a column shaft, 2 August 60 CE."
        ),
    },

    "lichtheim:ael3": {
        "title": "Ancient Egyptian Literature, Volume III: The Late Period",
        "author": "Miriam Lichtheim",
        "category": MODERN,
        "year": 1980,
        "publisher": "University of California Press",
        "obtain": "Academic libraries or University of California Press. ISBN 978-0-520-04020-5.",
    },

    "assmann:death-salvation": {
        "title": "Death and Salvation in Ancient Egypt",
        "author": "Jan Assmann",
        "category": MODERN,
        "year": 2005,
        "publisher": "Cornell University Press",
        "obtain": "Academic libraries, Cornell University Press, or JSTOR. ISBN 978-0-8014-4241-4.",
    },

    "macdonald:homeric-mark": {
        "title": "The Homeric Epics and the Gospel of Mark",
        "author": "Dennis R. MacDonald",
        "category": MODERN,
        "year": 2000,
        "publisher": "Yale University Press",
        "obtain": "Academic libraries or Yale University Press. ISBN 978-0-300-08012-4.",
    },

    "macdonald:nt-homer": {
        "title": "Does the New Testament Imitate Homer? Four Cases from the Acts of the Apostles",
        "author": "Dennis R. MacDonald",
        "category": MODERN,
        "year": 2003,
        "publisher": "Yale University Press",
        "obtain": "Academic libraries or Yale University Press. ISBN 978-0-300-09770-2.",
    },

    "moles:jesus-dionysus": {
        "title": "Jesus and Dionysus in The Acts of the Apostles and Early Christianity",
        "author": "John Moles",
        "category": MODERN,
        "year": 2006,
        "publisher": "Hermathena 180",
        "obtain": "Academic libraries or JSTOR. Stable article identifier 23041662.",
    },

    "sandnes:imitatio-homeri": {
        "title": "Imitatio Homeri? An Appraisal of Dennis R. MacDonald's Mimesis Criticism",
        "author": "Karl Olav Sandnes",
        "category": MODERN,
        "year": 2005,
        "publisher": "Journal of Biblical Literature 124.4",
        "obtain": "Academic libraries or JSTOR. DOI 10.2307/30041066.",
    },

    "brandon:zealots": {
        "title": "Jesus and the Zealots: A Study of the Political Factor in Primitive Christianity",
        "author": "S. G. F. Brandon",
        "category": MODERN,
        "year": 1967,
        "publisher": "Manchester University Press",
        "obtain": "Library / used bookstores. ISBN 978-0-7190-0325-5. Available on Internet Archive for borrowing.",
    },

    "brandon:fall": {
        "title": "The Fall of Jerusalem and the Christian Church",
        "author": "S. G. F. Brandon",
        "category": MODERN,
        "year": 1951,
        "publisher": "SPCK",
        "obtain": "Library / used bookstores. Available on Internet Archive for borrowing.",
    },

    "westcotthort:appendix": {
        "title": "The New Testament in the Original Greek: Introduction and Appendix",
        "author": "Brooke Foss Westcott and Fenton John Anthony Hort",
        "category": MODERN,
        "year": 1882,
        "publisher": "Macmillan",
        "urls": {
            "full": "https://archive.org/download/newtestamentinor82west/"
                    "newtestamentinor82west_djvu.txt",
        },
        "note": "Public domain. The Appendix section 'Notes on Select Readings' "
                "discusses the Matt 6:13 doxology: witnesses omitting it, the "
                "partial forms in k, the Sahidic, and the Old Syriac, and the "
                "full Syrian/Byzantine reading. OCR of the Greek is rough.",
    },

    "moultongeden:concordance": {
        "title": "A Concordance to the Greek Testament",
        "author": "W. F. Moulton and A. S. Geden (editors)",
        "category": MODERN,
        "year": 1897,
        "publisher": "T. & T. Clark",
        "urls": {
            "full": "https://archive.org/download/aconcordanceto00mouluoft/"
                    "aconcordanceto00mouluoft_djvu.txt",
        },
        # The scanned text prints page numbers only in some running heads, so
        # each cited page is located by the heading of its entry. The scan reads
        # the heading of the Christ entry as Latin letters.
        "passage_hints": {
            631: [r"^\s*ΜΕΣΣΙΑΣ"],
            1011: [r"^\s*XPIZTO"],
        },
        "note": "Public domain. Page 631 lists the two places of the Greek word "
                "for Messiah, John 1:41 (numbered 1:42 there) and 4:25. Pages "
                "1011-1018 list the places of the Greek word for Christ.",
    },

    "moultonmilligan:vocabulary": {
        "title": "The Vocabulary of the Greek Testament, Illustrated from the Papyri "
                 "and Other Non-Literary Sources",
        "author": "James Hope Moulton and George Milligan",
        "category": MODERN,
        "year": 1929,
        "publisher": "Hodder and Stoughton",
        "urls": {
            "full": "https://archive.org/download/vocabularyofgree00mouluoft/"
                    "vocabularyofgree00mouluoft_djvu.txt",
        },
        "passage_hints": {
            "s.v. ἀπάντησις": [r"^\s*ἀπάντησις\.\s*$"],
        },
        "note": "Public domain. Published in parts 1914-1929. The entry on "
                "ἀπάντησις says that the word seems to have been a kind of "
                "technical term for the official welcome of a newly arrived "
                "dignitary.",
    },

    "metzger:textual": {
        "title": "A Textual Commentary on the Greek New Testament",
        "author": "Bruce M. Metzger",
        "category": MODERN,
        "year": 1994,
        "publisher": "Deutsche Bibelgesellschaft / United Bible Societies",
        "obtain": (
            "Second edition, Stuttgart 1994, the companion volume to the UBS Greek "
            "New Testament, fourth edition. Library or used bookstores; available "
            "on Internet Archive for borrowing. The Matt 6:13 entry, pp. 13-14, lists "
            "the witnesses lacking the closing ascription and concludes it was "
            "composed, perhaps on the basis of 1 Chr 29:11-13, to adapt the prayer "
            "for liturgical use."
        ),
    },

    "schurer:jewishpeople2": {
        "title": "A History of the Jewish People in the Time of Jesus Christ, "
                 "Second Division, Vol. I",
        "author": "Emil Schürer, translated by Sophia Taylor and Peter Christie",
        "category": MODERN,
        "year": 1885,
        "publisher": "T. & T. Clark",
        "urls": {
            "full": "https://archive.org/download/historyofjewishp0201sch/"
                    "historyofjewishp0201sch_djvu.txt",
        },
        # The OCR text prints page numbers only in running heads, so the
        # cited page is located by the wording of the passage on it.
        "passage_hints": {
            185: [r"to\s+issue\s+warrants\s+to\s+the\s+congregations"],
        },
        "note": "Public domain. Section 23, the Sanhedrin, p. 185: its civil authority "
                "was restricted in the time of Christ to the eleven toparchies of Judaea "
                "proper. Jewish communities elsewhere regarded its orders as binding, "
                "and how far they obeyed depended on how far they were favourably "
                "disposed toward it.",
    },

    "deissmann:light": {
        "title": "Light from the Ancient East: The New Testament Illustrated by Recently "
                 "Discovered Texts of the Graeco-Roman World",
        "author": "Adolf Deissmann, translated by Lionel R. M. Strachan",
        "category": MODERN,
        "year": 1910,
        "publisher": "Hodder & Stoughton",
        "urls": {
            "full": "https://archive.org/download/lightfromancient00deis/"
                    "lightfromancient00deis_djvu.txt",
        },
        # The OCR text prints page numbers only in running heads, so the
        # cited page is located by the wording of the passage on it.
        "passage_hints": {
            379: [r"terms\s+in\s+the\s+Greek\s+East\s+for\s+the\s+Emperor"],
        },
        "note": "Public domain. Page 379: the verb of 2 Cor 5:20 and Eph 6:20, 'I am an "
                "ambassador', and its noun 'ambassador' were the proper terms in the "
                "Greek East for the Emperor's legate.",
    },

    "schaff:hcc1": {
        "title": "History of the Christian Church, Vol. I: Apostolic Christianity, "
                 "A.D. 1-100 (third revision)",
        "author": "Philip Schaff",
        "category": MODERN,
        "year": 1889,
        "publisher": "Charles Scribner's Sons",
        "urls": {
            "full": "https://archive.org/download/historyofchrist01scha/"
                    "historyofchrist01scha_djvu.txt",
        },
        # The OCR text prints page numbers only in running heads, so the
        # cited page is located by the wording of the passage on it.
        "passage_hints": {
            240: [r"so\s+generally\s+understood\s+throughout\s+the"],
        },
        "note": "Public domain. Section 24, The Miracle of Pentecost, p. 240: the "
                "Greek language was so generally understood throughout the Roman "
                "empire that the apostles scarcely needed any other, and all the "
                "writers of the New Testament used it.",
    },

    "schaff:hcc2": {
        "title": "History of the Christian Church, Vol. II: Ante-Nicene Christianity, "
                 "A.D. 100-325",
        "author": "Philip Schaff",
        "category": MODERN,
        "year": 1883,
        "publisher": "Charles Scribner's Sons",
        "urls": {
            "full": "https://archive.org/download/historyofchristi02scha/"
                    "historyofchristi02scha_djvu.txt",
        },
        # The OCR text prints page numbers only in running heads, so the
        # cited page is located by the wording of the passage on it.
        "passage_hints": {
            626: [r"used\s+the\s+Greek\s+language,\s+after\s+the\s+example"],
        },
        "note": "Public domain. Section 160, A General Estimate of the Fathers, "
                "p. 626: the earliest church fathers, even Clement of Rome, Hermas "
                "and Hippolytus at Rome, used the Greek language after the example "
                "of the apostles, and Latin became a medium of Christian literature "
                "through Tertullian at the end of the second century.",
    },

    "duchesne:early-history2": {
        "title": "Early History of the Christian Church, from its Foundation to the End of the Fifth Century, Vol. II",
        "author": "Louis Duchesne",
        "category": MODERN,
        "year": 1912,
        "publisher": "Longmans, Green, New York",
        "urls": {"full": "https://archive.org/download/earlyhistoryof02duch/earlyhistoryof02duch_djvu.txt"},
        "passage_hints": {
            "68--69": [r"twelve\s+representative\s+tombs"],
            "119--120": [r"confirmed\s+by\s+the\s+bishop\s+of\s+the\s+principal\s+city"],
            "159": [r"elected\s+by\s+the\s+clergy\s+and\s+the\s+faithful"],
        },
        "note": "Public domain. English translation from the fourth French edition.",
    },

    "mommsen:provinces2": {
        "title": "The Provinces of the Roman Empire from Caesar to Diocletian, Vol. II",
        "author": "Theodor Mommsen, translated by William P. Dickson",
        "category": MODERN,
        "year": 1886,
        "publisher": "Richard Bentley and Son",
        "urls": {
            "full": "https://archive.org/download/gri_33125009721214/"
                    "gri_33125009721214_djvu.txt",
        },
        # The OCR text prints page numbers only in running heads, so the
        # cited page is located by the wording of the passage on it.
        "passage_hints": {
            327: [r"In\s+the\s+Greek\s+provinces\s+of\s+the\s+empire\s+the\s+Greek"],
        },
        "note": "Public domain. Chapter 13, The African Provinces, p. 327: in the "
                "Greek provinces of the empire the Greek language prevailed in "
                "business and in direct intercourse with the imperial government "
                "and its officials.",
    },

    "nrsv:ue": {
        "title": "New Revised Standard Version Updated Edition",
        "author": "National Council of the Churches of Christ in the USA",
        "category": MODERN,
        "year": 2021,
        "publisher": "Friendship Press",
        "urls": {
            "matt6": "https://www.biblegateway.com/passage/"
                     "?search=Matthew%206%3A13&version=NRSVUE",
        },
        "note": "Matthew 6:13 ends at 'rescue us from the evil one'; the footnote "
                "reads 'Other ancient authorities add, in some form, For the kingdom "
                "and the power and the glory are yours forever. Amen'.",
    },

    "ccc": {
        "title": "Catechism of the Catholic Church",
        "author": "Catholic Church",
        "category": MODERN,
        "year": 1997,
        "publisher": "Libreria Editrice Vaticana",
        "urls": {
            "tradition": "https://www.vatican.va/archive/ENG0015/__PK.HTM",
            "sonofgod": "https://www.vatican.va/archive/ENG0015/__P1G.HTM",
            "judgment": "https://www.vatican.va/archive/ENG0015/__P1W.HTM",
            "orders": "https://www.vatican.va/archive/ENG0015/__P4U.HTM",
            "lordsprayer": "https://www.vatican.va/archive/ENG0015/__P9V.HTM",
        },
        "first_and_last_paragraph_by_page": {
            "tradition": (75, 79),
            "sonofgod": (441, 445),
            "judgment": (678, 679),
            "orders": (1554, 1571),
            "lordsprayer": (2759, 2760),
        },
        "note": "Second edition. Paragraph 77, quoting Dei Verbum 7, states that "
                "the apostles left bishops as their successors, and its note cites "
                "Irenaeus, Adv. haer. 3.3.1. Paragraph 441 states that the Old "
                "Testament gives "
                "the title 'son of God' to the angels, the Chosen People, the "
                "children of Israel and their kings. Paragraph 679 states that one "
                "who rejects grace in this life already judges oneself, citing "
                "John 3:18. Paragraph 1554 names bishops, priests and deacons as "
                "the ministry's degrees and quotes Ignatius, Ad Trall. 3.1, on "
                "revering the deacons, the bishop and the presbyters. Paragraph "
                "2760, in the article on the Lord's Prayer, "
                "states that liturgical usage concluded the prayer with a doxology "
                "very early, citing Didache 8.2 and Apostolic Constitutions 7.24.1.",
    },

    "catholic:disciplina": {
        "title": "Discipline of the Secret (The Catholic Encyclopedia, Vol. 5)",
        "author": "Arthur Stapylton Barnes",
        "category": MODERN,
        "year": 1909,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/05032a.htm",
        },
        "note": "Public-domain reference article summarizing early Christian "
                "graded catechetical instruction (disciplina arcani), citing "
                "Basil's On the Holy Spirit 27 and Cyril of Jerusalem's "
                "Catechetical Discourses (Procatechesis 12).",
    },

    "catholic:apocatastasis": {
        "title": "Apocatastasis (The Catholic Encyclopedia, Vol. 1)",
        "author": "Pierre Batiffol",
        "category": MODERN,
        "year": 1907,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/01599a.htm",
        },
        "note": "Public-domain reference article, printed on pages 599-600 of "
                "volume 1. Page 599 opens the article with the doctrine that "
                "all free creatures will share in the grace of salvation and "
                "says that, as a rule, Origen teaches the final restoration of "
                "all intelligent creatures to friendship with God. Page 600 "
                "names De Principiis III.6.6 as Origen's palmary text and lists "
                "later holders of the doctrine as a belief in universal "
                "salvation. The page break was read in the archive.org scan "
                "catholicencyclop01herbuoft (1907): the page-600 header falls "
                "inside 'to heal the impenitent | sinner', and the printed "
                "opening reads 'shall share' where New Advent reads 'will "
                "share'.",
        "passage_hints": {
            "599": [r"final\s+restoration\s+of\s+all\s+intelligent\s+creatures",
                    r"share\s+in\s+the\s+grace\s+of\s+salvation"],
            "600": [r"palmary\s+text\s+of\s+Origen",
                    r"belief\s+in\s+a\s+universal\s+salvation"],
        },
    },

    "catholic:martyrology": {
        "title": "Martyrology (The Catholic Encyclopedia, Vol. 9)",
        "author": "Hippolyte Delehaye",
        "category": MODERN,
        "year": 1910,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/09741a.htm",
        },
        "note": "Public-domain reference article, printed on pages 740-742 of "
                "volume 9. Page 740 calls the Hieronymian Martyrology the most "
                "celebrated and important general martyrology, in a sentence "
                "that ends on page 741 with its false attribution to Jerome. "
                "Page 741 dates it to Italy in the second half of the fifth "
                "century, names a general martyrology of the Eastern churches "
                "among its chief sources, and places that source at Nicomedia, "
                "written in Greek. The page breaks were read in the archive.org "
                "scans catholicencyclop0009char and catholicencyclop0009char_j5v3 "
                "(1910). In both, the page-741 header falls inside 'erroneously "
                "| attributed to St. Jerome' and the Nicomedia line stands above "
                "the page-742 header. In catholicencyclop0009char the article "
                "opens below the page-740 header; the j5v3 OCR reads that page "
                "number as '~'. The New Advent page code 09741a does not give "
                "the printed first page.",
        "passage_hints": {
            "740--741": [r"second\s+half\s+of\s+the\s+fifth\s+century",
                         r"most\s+celebrated\s+and\s+important"],
        },
    },

    "catholic:hermas": {
        "title": "Hermas (The Catholic Encyclopedia, Vol. 7)",
        "author": "John Chapman",
        "category": MODERN,
        "year": 1910,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/07268b.htm",
        },
        "note": "Public-domain reference article, printed on pages 268-271 of "
                "volume 7. Page 268 says the Shepherd had great authority in "
                "ancient times and was ranked with Holy Scripture, and that it "
                "stands with the Epistle of Barnabas at the end of the New "
                "Testament in the Sinaitic Bible and between the Acts of the "
                "Apostles and the Acts of Paul in the stichometrical list of the "
                "Codex Claromontanus. Page 269 summarizes the visions: the Church "
                "appears as an aged woman, weak and helpless from the sins of the "
                "faithful, then made younger through penance, yet wrinkled and "
                "with white hair, then quite young but still with white hair "
                "('the Church of the forgiven'), and lastly as a Bride ('the "
                "Church of the end of the days'). The same page has the fifth "
                "vision introduce the Angel of repentance in the guise of a "
                "shepherd, and calls the book an ethical, not a theological, "
                "work whose intention is above all to preach repentance. Page "
                "270 finds its matter rather dull to us moderns. The page breaks "
                "were read in the archive.org scan catholicencyclop07herbuoft "
                "(1910), leaves 310-312.",
        "passage_hints": {
            "268": [r"great\s+authority\s+in\s+ancient\s+times",
                    r"stichometrical\s+list"],
            "269": [r"made\s+younger\s+through\s+penance",
                    r"Church\s+of\s+the\s+forgiven",
                    r"intention\s+is\s+above\s+all\s+to\s+preach\s+repentance"],
            "270": [r"rather\s+dull\s+to\s+us\s+moderns"],
        },
    },

    "catholic:africanus": {
        "title": "Julius Africanus (The Catholic Encyclopedia, Vol. 8)",
        "author": "Adrian Fortescue",
        "category": MODERN,
        "year": 1910,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/08565a.htm",
        },
        "note": "Public-domain reference article, printed on pages 565-566 of "
                "volume 8. Page 565 gives Julius Africanus' dates as c. 160 to "
                "c. 240, calls him the father of Christian chronography, and "
                "says he is important chiefly because of his influence on "
                "Eusebius. The same page says his Chronicle in five books runs "
                "from the Creation to the third year of Elagabalus, AD 221. The "
                "page breaks were read in the archive.org scan "
                "catholicencyclop08herbuoft (1910).",
        "passage_hints": {
            "565": [r"c\.\s*160\s*-\s*c\.\s*240",
                    r"father\s+of\s+Christian\s+chronography"],
        },
    },

    "catholic:eusebius": {
        "title": "Eusebius of Caesarea (The Catholic Encyclopedia, Vol. 5)",
        "author": "Francis Joseph Bacchus",
        "category": MODERN,
        "year": 1909,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/05617b.htm",
        },
        "note": "Public-domain reference article, printed on pages 617-622 of "
                "volume 5. Page 617 dates Eusebius from about 260 to before "
                "341. Page 620 says the ninth book of the Church History was "
                "completed between the defeat of Maxentius in 312 and "
                "Constantine's first rupture with Licinius in 314, and that the "
                "tenth book records the defeat of Licinius in 323 and was "
                "completed before the death of Crispus in 326. The page breaks "
                "were read in the archive.org scan catholicencyclop05herbuoft "
                "(1909).",
        "passage_hints": {
            "620": [r"History\s+records\s+the\s+defeat\s+of\s+Licinius\s+in\s+323",
                    r"first\s+rupture\s+with\s+Licinius\s+in\s+314"],
        },
    },

    "catholic:hegesippus": {
        "title": "St. Hegesippus (The Catholic Encyclopedia, Vol. 7)",
        "author": "John Chapman",
        "category": MODERN,
        "year": 1910,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/07194a.htm",
        },
        "note": "Public-domain reference article, printed on pages 194-195 of "
                "volume 7. Page 194 calls Hegesippus a writer of the second "
                "century, known to us almost exclusively from Eusebius, who "
                "wrote five books of Memoirs against the Gnostics and Marcion. "
                "Page 195 says Eusebius has him come to Rome under Anicetus and "
                "stay until Eleutherus. The page breaks were read in the "
                "archive.org scan catholicencyclop07herbuoft (1910).",
        "passage_hints": {
            "194": [r"writer\s+of\s+the\s+second\s+century",
                    r"known\s+to\s+us\s+almost\s+exclusively\s+from\s+Eusebius"],
        },
    },

    "catholic:jerusalem": {
        "title": "Jerusalem (A.D. 71-1099) (The Catholic Encyclopedia, Vol. 8)",
        "author": "Adrian Fortescue",
        "category": MODERN,
        "year": 1910,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/08355a.htm",
        },
        "note": "Public-domain reference article, part II of the article "
                "Jerusalem, printed on pages 355-361 of volume 8. Page 356 says "
                "that after the death of James the surviving Apostles and other "
                "disciples at Jerusalem chose Simeon, son of Cleophas, to "
                "succeed him, that he was bishop at the destruction of 70, and "
                "that he was crucified under Trajan about 106 or 107. The page "
                "breaks were read in the archive.org scan "
                "catholicencyclop08herbuoft (1910).",
        "passage_hints": {
            "356": [r"chose\s+Simeon,\s+son\s+of\s+Cleophas",
                    r"crucified\s+under\s+Trajan"],
        },
    },

    "catholic:otcanon": {
        "title": "Canon of the Holy Scriptures (The Catholic Encyclopedia, Vol. 3)",
        "author": "George J. Reid",
        "category": MODERN,
        "year": 1908,
        "publisher": "Robert Appleton Company",
        "urls": {
            "full": "https://www.newadvent.org/cathen/03267a.htm",
        },
        "note": "Public-domain reference article, printed on pages 267-279 of "
                "volume 3, whose Old Testament part New Advent prints as 'Canon "
                "of the Old Testament'. Under the heading on the Old Testament "
                "canon in the Church of the first three centuries, page 272 says "
                "that the sixth-century Biblical manuscript known as the Codex "
                "Claromontanus contains a catalogue that dates from that period, "
                "and it attributes the narrower dating, an Alexandrian origin "
                "about contemporary with Origen, to two modern scholars. The page "
                "was read in the archive.org scan catholicencyclop03herbuoft "
                "(1908), leaf 321, whose running header prints page 272; the "
                "scan's page-number file labels that leaf 273. The printed text "
                "reads 'Biblical MS.' where New Advent reads 'Biblical "
                "manuscript'.",
        "passage_hints": {
            "272": [r"Claromontanus\W+contains\s+a\s+catalogue",
                    r"dates\s+from\s+the\s+period\s+under\s+examination"],
        },
    },

    "jewish:esdras": {
        "title": "Esdras, Books of (The Jewish Encyclopedia, Vol. 5)",
        "author": "Richard Gottheil, Enno Littmann and Kaufmann Kohler",
        "category": MODERN,
        "year": 1903,
        "publisher": "Funk and Wagnalls",
        "urls": {
            "full": "https://www.jewishencyclopedia.com/articles/5852-esdras-books-of",
        },
        "note": "Public-domain reference article, printed on pages 219-222 of "
                "volume 5. Page 221 summarizes the fifth vision of II Esdras "
                "(4 Ezra): the eagle is the fourth kingdom seen by Daniel and "
                "the lion is the Messiah. Under 'Date and Value' the same page "
                "says the eagle 'undoubtedly represents the Roman empire', with "
                "most critics taking its three heads as Vespasian, Titus and "
                "Domitian. The page was read in the scan the site links for it "
                "(pages/HM5M221P.jpg).",
        "passage_hints": {
            "221": [r"undoubtedly\s+represents\s+the\s+Roman\s+empire",
                    r"fourth\s+kingdom\s+seen\s+by\s+Daniel"],
        },
    },

    "jewish:sibyl": {
        "title": "Sibyl (The Jewish Encyclopedia, Vol. 11)",
        "author": "Richard Gottheil and Samuel Krauss",
        "category": MODERN,
        "year": 1905,
        "publisher": "Funk and Wagnalls",
        "urls": {
            "full": "https://www.jewishencyclopedia.com/articles/13629-sibyl",
        },
        "note": "Public-domain reference article, printed on pages 319-323 of "
                "volume 11. Page 322 says the poet of the fourth Sibylline book "
                "alludes to the destruction of Jerusalem by the Romans "
                "(Greek lines 115-127) and declares the eruption of Vesuvius a "
                "punishment for it (130-136); the page prints the eruption's "
                "year as 79 B.C., an error for AD 79. The page was read in the "
                "scan the site links for it (pages/D11L322Q.jpg).",
        "passage_hints": {
            "322": [r"eruption\s+of\s+Vesuvius",
                    r"destruction\s+of\s+Jerusalem\s+by\s+the\s+Romans"],
        },
    },

    "jewish:antigonus": {
        "title": "Antigonus Mattathias (The Jewish Encyclopedia, Vol. 1)",
        "author": "Louis Ginzberg",
        "category": MODERN,
        "year": 1901,
        "publisher": "Funk and Wagnalls",
        "urls": {
            "full": "https://www.jewishencyclopedia.com/articles/1580-antigonus-mattathias",
        },
        "note": "Public-domain reference article, printed on pages 628-629 of "
                "volume 1. Page 629 says this last king of the Hasmonean house "
                "was taken to Antioch 'and there fell beneath the "
                "executioner's ax', the first time that the Romans had ever "
                "thus put a king to death. The page was read in the scan the "
                "site links for it (pages/DI1I629T.jpg).",
        "passage_hints": {
            "629": [r"fell\s+beneath\s+the\s+executioner's\s+ax",
                    r"last\s+king\s+of\s+the\s+Hasmonean\s+house"],
        },
    },

    "jewish:genealogy": {
        "title": "Genealogy (The Jewish Encyclopedia, Vol. 5)",
        "author": "Emil G. Hirsch",
        "category": MODERN,
        "year": 1903,
        "publisher": "Funk and Wagnalls",
        "urls": {
            "full": "https://www.jewishencyclopedia.com/articles/6577-genealogy",
        },
        "note": "Public-domain reference article, printed on pages 596-598 of "
                "volume 5. Page 597 says that Josephus corroborates the fact "
                "that a record of the pedigrees of the priests was kept "
                "(Contra Apionem 1.7; Vita 1), and that 'it is assumed that "
                "under Herod I. all genealogical rolls kept in the Temple were "
                "destroyed'. The page was read in the scan the site links for "
                "it (pages/OE5E597X.jpg).",
        "passage_hints": {
            "597": [r"assumed\s+that\s+under\s+Herod\s+I\.\s+all\s+genealogical\s+rolls",
                    r"record\s+of\s+the\s+pedigrees\s+of\s+the\s+priests\s+was\s+kept"],
        },
    },

    "salmon:africanus": {
        "title": "Africanus, Julius (A Dictionary of Christian Biography and "
                 "Literature to the End of the Sixth Century A.D.)",
        "author": "George Salmon",
        "category": MODERN,
        "year": 1911,
        "publisher": "John Murray, London",
        "urls": {
            "full": "https://en.wikisource.org/wiki/Dictionary_of_Christian_"
                    "Biography_and_Literature_to_the_End_of_the_Sixth_Century/"
                    "Africanus,_Julius",
        },
        "note": "Public-domain reference article, printed on pages 7-8 of the "
                "one-volume edition by Henry Wace and William C. Piercy. Page 7 "
                "says that in his letter to Aristides Africanus explains the "
                "two genealogies of Jesus by the levirate law of the Jews, an "
                "explanation 'professing to be traditionally derived from the "
                "Desposyni (or descendants of the kindred of our Lord)'. The "
                "page breaks were read in the Wikisource transcription, which "
                "marks them.",
        "passage_hints": {
            "7": [r"founded\s+on\s+the\s+levirate\s+law\s+of\s+the\s+Jews",
                  r"professing\s+to\s+be\s+traditionally\s+derived\s+from\s+the\s+Desposyni"],
        },
    },

    "sweet:genealogy": {
        "title": "Genealogy of Jesus Christ, The (The International Standard "
                 "Bible Encyclopaedia, Vol. 2)",
        "author": "Louis Matthews Sweet",
        "category": MODERN,
        "year": 1915,
        "publisher": "Howard-Severance, Chicago",
        "urls": {
            "full": "https://archive.org/details/bibleencyclopedi02orruoft",
        },
        "note": "Public-domain reference article, printed on pages 1196-1199 "
                "of volume 2. Page 1198 takes Jeremiah 22:30 as a reasonable "
                "explanation of why Shealtiel is Jeconiah's son in Matthew and "
                "Neri's in Luke: 'it might be thought necessary to provide in "
                "the genealogy an heir not of their blood for the two disgraced "
                "and proscribed members of the royal house'. It also says that "
                "'the authorities have been divided as to whether Lk's genealogy "
                "is Joseph's, as appears, or Mary's'. The page was read in the "
                "scan at the URL (leaf 548).",
        "passage_hints": {
            "1198": [r"an\s+heir\s+not\s+of\s+their\s+blood",
                     r"a\s+reasonable\s+explanation\s+at\s+once\s+appears",
                     r"authorities\s+have\s+been\s+divided"],
        },
    },

    "gardner:poland": {
        "title": "Poland: A Study in National Idealism",
        "author": "Monica M. Gardner",
        "category": MODERN,
        "year": 1915,
        "publisher": "Burns & Oates, London",
        "urls": {
            "full": "https://archive.org/download/polandstudyinnat00garduoft/"
                    "polandstudyinnat00garduoft_djvu.txt",
        },
        "note": "Public domain (archive.org scan polandstudyinnat00garduoft). "
                "Chapter II, The National Literature of Poland, sets out "
                "Polish Messianism on pages 35 and 38-39.",
        "passage_hints": {
            "35": [r"Poland,\s+says\s+Messianism"],
            "38--39": [r"The\s+last\s+word\s+of\s+Messianism"],
        },
    },

    "nabre": {
        "title": "New American Bible, Revised Edition",
        "author": "Confraternity of Christian Doctrine",
        "category": MODERN,
        "year": 2011,
        "publisher": "Confraternity of Christian Doctrine",
        "urls": {
            "1timothy_intro": "https://bible.usccb.org/bible/1timothy/0",
            "mark13": "https://bible.usccb.org/bible/mark/13",
        },
        "passage_hints": {
            "note on Mark 13:3--37": [r"The response to their questions was Jesus"],
        },
        "note": "The introduction to 1 Timothy, which covers all three Pastoral "
                "Epistles, says Pauline authorship went unchallenged from the late "
                "second century to the nineteenth and has been questioned since; "
                "most scholars are convinced Paul could not have been responsible "
                "for their vocabulary and style, while a second group holds on "
                "statistical evidence that they are Pauline; if only remotely "
                "Pauline, their date may be as late as the early second century. "
                "The note on Mark 13:3-37 says intervention will occur only after "
                "destruction (Mk 13:24-27), which will happen before the end of "
                "the first Christian generation (Mk 13:28-31), while Luke sets the "
                "parousia at a later date, after the time of the Gentiles (Lk 21:24).",
    },

    "nabre:revelation": {
        "title": "Introduction to the Book of Revelation and Notes on Revelation 17 "
                 "(New American Bible, Revised Edition)",
        "author": "Confraternity of Christian Doctrine",
        "category": MODERN,
        "year": 2011,
        "publisher": "Confraternity of Christian Doctrine",
        "urls": {
            "revelation_intro": "https://bible.usccb.org/bible/revelation/0",
            "revelation_17": "https://bible.usccb.org/bible/revelation/17",
        },
        "note": "The introduction describes Revelation as an account of visions "
                "in symbolic and allegorical language borrowed extensively from "
                "the Old Testament and says the book itself suggests the crisis "
                "was ruthless persecution of the early church by the Roman "
                "authorities; the note on 17:1-6 calls Babylon the symbolic name "
                "of Rome, and the note on 17:9 places the seven hills in Rome.",
    },

    "machiela:aramaic-scrolls": {
        "title": "A Handbook of the Aramaic Scrolls from the Qumran Caves: "
                 "Manuscripts, Language, and Scribal Practices",
        "author": "Daniel A. Machiela",
        "category": MODERN,
        "year": 2023,
        "publisher": "Brill (Studies on the Texts of the Desert of Judah 140), "
                     "open access under CC BY-NC-ND 4.0",
        "urls": {
            "doi": "https://doi.org/10.1163/9789004513815",
            "full": "https://archive.org/download/"
                    "machiela-2022-a-handbook-of-the-aramaic-scrolls-from-the-qumran-caves/"
                    "Machiela%202022%20A%20Handbook%20of%20the%20Aramaic%20Scrolls%20from%20the%20Qumran%20Caves.pdf",
        },
        "note": "Page 254, the profile of 4Q246 (Apocryphon of Daniel): script "
                "\"Early Herodian formal\"; proposed palaeographic date "
                "\"33-1 BCE (Milik); ca. 25 BCE (Puech)\". Page 380, Table 1, "
                "lists 4Q246 at 33-1 BCE with the alternate date ca. 25 BCE.",
    },

    "tabor:dynasty": {
        "title": "The Jesus Dynasty: The Hidden History of Jesus, His Royal Family, and the Birth of Christianity",
        "author": "James D. Tabor",
        "category": MODERN,
        "year": 2006,
        "publisher": "Simon & Schuster",
        "urls": {
            "full": "https://archive.org/download/the-jesus-dynasty-james-d.-tabor_202301/"
                    "The%20Jesus%20Dynasty%20%28James%20D.%20Tabor%29_djvu.txt",
        },
        "passage_hints": {
            "4": [r"twelve regional officials"],
            "23--26": [r"of names associated with the Jesus family"],
            "25": [r"Several pointed out that the name Mary"],
            "25--26": [r"although the names were interesting"],
            "49": [r"Luke and Matthew give Jesus no human father"],
            "49--52": [r"LEGAL LINEAGE AND"],
            "79": [r"an aged man known as"],
            "162--163": [r"inner cabinet or Council of Twelve"],
            "309": [r"expectations of the coming of Two Messiahs"],
        },
    },

    "tabor:patio2012": {
        "title": "A Preliminary Report of a Robotic Camera Exploration of a Sealed "
                 "1st Century Tomb in East Talpiot, Jerusalem",
        "author": "James D. Tabor",
        "category": MODERN,
        "year": 2012,
        "publisher": "Bible and Interpretation (online report)",
        "urls": {
            "full": "https://web.archive.org/web/20190909213207id_/"
                    "http://www.bibleinterp.com/PDFs/Tabor2.pdf",
        },
        "note": "Freely published report. Original bibleinterp.com page is gone; "
                "the live bibleinterp.arizona.edu article page renders empty, so the "
                "URL is a Wayback Machine capture of the full PDF (47 pages). "
                "Later captures of the same PDF are truncated at 1 MB.",
    },

    "taborjacobovici:discovery2012": {
        "title": "The Jesus Discovery: The New Archaeological Find That Reveals the Birth of Christianity",
        "author": "James D. Tabor and Simcha Jacobovici",
        "category": MODERN,
        "year": 2012,
        "publisher": "Simon & Schuster",
        "obtain": "Libraries, bookstores. Internet Archive borrowing (jesusdiscoveryne0000tabo).",
    },

    "eisenman:james": {
        "title": "James the Brother of Jesus: The Key to Unlocking the Secrets of Early Christianity and the Dead Sea Scrolls",
        "author": "Robert Eisenman",
        "category": MODERN,
        "year": 1997,
        "publisher": "Viking",
        "obtain": "Libraries, used bookstores. ISBN 978-0-14-025773-4. Internet Archive borrowing.",
    },

    "maccoby:revolution": {
        "title": "Revolution in Judea: Jesus and the Jewish Resistance",
        "author": "Hyam Maccoby",
        "category": MODERN,
        "year": 1973,
        "publisher": "Ocean Books",
        "urls": {
            "full": "https://archive.org/download/revolution-in-judaea-jesus-hyam-maccoby/"
                    "Revolution%20in%20Judaea%20-%20Jesus%20%28Hyam%20Maccoby%29_djvu.txt",
        },
        "passage_hints": {
            "132": [r"making a bid for power as a literal"],
        },
    },

    "thiering:jesusman": {
        "title": "Jesus the Man: A New Interpretation from the Dead Sea Scrolls",
        "author": "Barbara Thiering",
        "category": MODERN,
        "year": 1992,
        "publisher": "Doubleday",
        "obtain": "Libraries, used bookstores. ISBN 978-0-385-47375-8.",
    },

    "jacobovici:tomb": {
        "title": "The Jesus Family Tomb: The Discovery, the Investigation, and the Evidence That Could Change History",
        "author": "Simcha Jacobovici and Charles Pellegrino",
        "category": MODERN,
        "year": 2007,
        "publisher": "HarperSanFrancisco",
        "obtain": "Libraries, bookstores. ISBN 978-0-06-119200-2.",
    },

    "baigent:holyblood": {
        "title": "Holy Blood, Holy Grail",
        "author": "Michael Baigent, Richard Leigh, and Henry Lincoln",
        "category": MODERN,
        "year": 1982,
        "publisher": "Jonathan Cape",
        "urls": {
            "full": "https://archive.org/download/HolyBloodholyGrail/HolyBloodholyGrail_djvu.txt",
        },
    },

    "park:ekklesia": {
        "title": "Paul's Ekklesia as a Civic Assembly",
        "author": "Young-Ho Park",
        "category": MODERN,
        "year": 2015,
        "publisher": "Mohr Siebeck",
        "obtain": "Academic libraries. ISBN 978-3-16-153805-3. Mohr Siebeck website.",
    },

    "esler:galatians": {
        "title": "Galatians",
        "author": "Philip F. Esler",
        "category": MODERN,
        "year": 1998,
        "publisher": "Routledge",
        "obtain": "Libraries, bookstores. ISBN 978-0-415-11037-1.",
    },

    "vankooten:ekklesia": {
        "title": "Ἐκκλησία τοῦ θεοῦ: The 'Church of God' and the Civic Assemblies (ἐκκλησίαι) of the Greek Cities in the Roman Empire",
        "author": "George H. van Kooten",
        "category": MODERN,
        "year": 2012,
        "publisher": "New Testament Studies 58(4), pp. 522-548",
        "doi": "10.1017/S002868851200015X",
        "obtain": "Cambridge Core.",
        "urls": {
            "full": "https://pure.rug.nl/ws/portalfiles/portal/14258854/"
                    "2012_-_Ekklhsia_tou_theou.pdf",
        },
        "note": "Author manuscript from the University of Groningen research portal.",
        "passage_hints": {
            547: [r"characterize the Christian.*alternative organization"],
        },
    },

    "zuiderhoek:political-sociology": {
        "title": "On the Political Sociology of the Imperial Greek City",
        "author": "Andries Johan Zuiderhoek",
        "category": MODERN,
        "year": 2008,
        "publisher": "Greek, Roman and Byzantine Studies 48(4), pp. 417-445",
        "urls": {
            "full": "https://docslib.org/doc/4009/"
                    "on-the-political-sociology-of-the-imperial-greek-city-arjan-zuiderhoek",
        },
        "note": "Full-text mirror; official record: http://hdl.handle.net/1854/LU-445655.",
    },

    "bauckham:eyewitnesses": {
        "title": "Jesus and the Eyewitnesses: The Gospels as Eyewitness Testimony",
        "author": "Richard Bauckham",
        "category": MODERN,
        "year": 2006,
        "publisher": "Eerdmans",
        "obtain": "Widely available. ISBN 978-0-8028-3162-0. Libraries, bookstores, Kindle.",
    },

    "hengel:fourgospels": {
        "title": "The Four Gospels and the One Gospel of Jesus Christ",
        "author": "Martin Hengel",
        "category": MODERN,
        "year": 2000,
        "publisher": "SCM Press",
        "obtain": "Libraries. ISBN 978-0-334-02826-7.",
    },

    "burridge:gospels": {
        "title": "What Are the Gospels? A Comparison with Graeco-Roman Biography",
        "author": "Richard A. Burridge",
        "category": MODERN,
        "year": 2004,
        "publisher": "Eerdmans",
        "obtain": "Libraries. ISBN 978-0-8028-0971-1.",
        "note": "Second edition; first published by Cambridge University Press in 1992.",
    },

    "raglan:hero": {
        "title": "The Hero: A Study in Tradition, Myth, and Drama",
        "author": "Lord Raglan",
        "category": MODERN,
        "year": 1936,
        "publisher": "Methuen",
        "obtain": "Libraries; reprinted in Segal (ed.), In Quest of the Hero, Princeton 1990. "
                  "Scans on archive.org (identifiers herostudyintradi00ragl, in.ernet.dli.2015.101509) are lending copies without OCR text.",
    },

    "schweitzer:quest": {
        "title": "The Quest of the Historical Jesus",
        "author": "Albert Schweitzer",
        "category": MODERN,
        "year": 1910,
        "publisher": "Adam and Charles Black",
        "obtain": "Public domain (Montgomery translation, 1910). Scans on archive.org (identifier in.ernet.dli.2015.114136).",
    },

    "brown:johannine": {
        "title": "The Community of the Beloved Disciple",
        "author": "Raymond E. Brown",
        "category": MODERN,
        "year": 1979,
        "publisher": "Paulist Press",
        "obtain": "Widely available. ISBN 978-0-8091-2174-5. Libraries, bookstores.",
    },

    "hurtado:lordjc": {
        "title": "Lord Jesus Christ: Devotion to Jesus in Earliest Christianity",
        "author": "Larry W. Hurtado",
        "category": MODERN,
        "year": 2003,
        "publisher": "Eerdmans",
        "obtain": "Widely available. ISBN 978-0-8028-6070-5. Libraries, bookstores, Kindle.",
    },

    "johnson:writings": {
        "title": "The Writings of the New Testament: An Interpretation",
        "author": "Luke Timothy Johnson",
        "category": MODERN,
        "year": 1999,
        "publisher": "Fortress Press",
        "obtain": "Libraries, bookstores. ISBN 978-0-8006-3439-9.",
    },

    "meeks:urban": {
        "title": "The First Urban Christians: The Social World of the Apostle Paul",
        "author": "Wayne A. Meeks",
        "category": MODERN,
        "year": 2003,
        "publisher": "Yale University Press",
        "obtain": "Widely available. ISBN 978-0-300-09861-7. Libraries, bookstores.",
    },

    "sanders:jesus": {
        "title": "The Historical Figure of Jesus",
        "author": "E. P. Sanders",
        "category": MODERN,
        "year": 1993,
        "publisher": "Penguin",
        "urls": {
            "full": "https://archive.org/download/historical-figure-of-jesus-e.-p.-sanders/"
                    "Historical%20Figure%20of%20Jesus%20%28E.P.%20Sanders%29_djvu.txt",
        },
        "passage_hints": {
            "10": [r"Jesus was born c\. 4 BCE, near the time of the death of"],
            "10--11": [r"Jesus was born c\. 4 BCE, near the time of the death of"],
            "11": [r"the decisive fact is that Matthew dates Jesus"],
            "12": [r"Nazareth itself was quite a small village"],
            "57": [r"made use of, and thus preserved, individual units"],
            "59": [r"these small units were written down and collected"],
            "81": [r"Israel would be born in Bethlehem, the city of David"],
            "85": [r"clearest cases of invention are in the birth narratives"],
            "85--86": [r"clearest cases of invention are in the birth narratives"],
            "86": [r"not possible for both these stories to be accurate"],
            "88": [r"Matthew cites a statement in Hosea"],
            "104": [r"minor village, since it is not mentioned in the Hebrew Bible"],
            "120": [r"restoration of the people of Israel"],
            "182": [r"this tradition passes with flying colours"],
            "205": [r"Disputes over the law were part and parcel of Jewish life"],
            "215": [r"obvious or serious transgression"],
            "248": [r"He thought therefore that he was in"],
            "261": [r"tribes of Israel were again assembled"],
        },
    },

    "vermes:jesus": {
        "title": "Jesus the Jew: A Historian's Reading of the Gospels",
        "author": "Geza Vermes",
        "category": MODERN,
        "year": 1973,
        "publisher": "Collins",
        "urls": {
            "full": "https://archive.org/download/jesus-the-jew-geza-vermes_202209/"
                    "Jesus%20the%20Jew%20%28Geza%20Vermes%29_djvu.txt",
        },
        "passage_hints": {
            "20": [r"The main Gospel, as opposed to the birth stories in Matthew"],
            "20--21": [r"The main Gospel, as opposed to the birth stories in Matthew"],
            "21": [r"implies that his birthplace was Nazareth"],
            "220": [r"One last source must be examined, the work of Philo"],
        },
    },

    "dodd:fourthgospel": {
        "title": "The Interpretation of the Fourth Gospel",
        "author": "C. H. Dodd",
        "category": MODERN,
        "year": 1953,
        "publisher": "Cambridge University Press",
        "obtain": "Libraries. ISBN 978-0-521-09517-7. Still in print from CUP.",
    },

    "borgen:philo": {
        "title": "Philo, John, and Paul: New Perspectives on Judaism and Early Christianity",
        "author": "Peder Borgen",
        "category": MODERN,
        "year": 1987,
        "publisher": "Scholars Press",
        "obtain": "Academic libraries. Out of print. Internet Archive borrowing.",
    },

    "boyarin:jewishgospels": {
        "title": "The Jewish Gospels: The Story of the Jewish Christ",
        "author": "Daniel Boyarin",
        "category": MODERN,
        "year": 2012,
        "publisher": "The New Press",
        "obtain": "Widely available. ISBN 978-1-59558-878-4. Libraries, bookstores, Kindle.",
    },

    "runia:philo": {
        "title": "Philo in Early Christian Literature",
        "author": "David T. Runia",
        "category": MODERN,
        "year": 1993,
        "publisher": "Van Gorcum",
        "obtain": "Academic libraries. ISBN 978-90-232-2741-1.",
    },

    "schrader:martha": {
        "title": "Was Martha of Bethany Added to the Fourth Gospel in the Second Century?",
        "author": "Elizabeth Schrader Polczer",
        "category": MODERN,
        "year": 2017,
        "publisher": "Harvard Theological Review (article)",
        "urls": {
            "full": "https://waynenorthey.com/wp-content/uploads/2022/08/Schrader-18.May_.2016.pdf",
        },
        "note": "Pre-print PDF. Published version: HTR 110:3 (2017).",
    },

    "ilan:lexicon": {
        "title": "Lexicon of Jewish Names in Late Antiquity, Part I: Palestine 330 BCE–200 CE",
        "author": "Tal Ilan",
        "category": MODERN,
        "year": 2002,
        "publisher": "Mohr Siebeck",
        "obtain": "Academic libraries. Mohr Siebeck, Tübingen 2002.",
    },

    "liddellscott:lexicon": {
        "title": "A Greek-English Lexicon",
        "author": "Henry George Liddell and Robert Scott, revised by Henry Stuart Jones",
        "category": MODERN,
        "year": 1940,
        "publisher": "Clarendon Press",
        "obtain": "Online by headword at https://lsj.gr/wiki/ (for example https://lsj.gr/wiki/διάκονος). "
                  "Print: Clarendon Press, Oxford 1940 (9th ed.).",
    },

    "rose:mass": {
        "title": "Clothes Don't Make the Mass (U.S. Catholic 77, no. 7, July 2012, pp. 23-27)",
        "author": "Molly Jo Rose",
        "category": MODERN,
        "year": 2012,
        "publisher": "U.S. Catholic",
        "obtain": (
            "Article and survey at https://uscatholic.org/articles/201206/clothes-dont-make-the-mass/ , readable "
            "without an account. Statement 5 of the survey, 'I admit to sometimes being judgmental of what other "
            "people wear to Mass', has 72% agree, 22% disagree and 6% other. Statement 4, 'I have felt judged by other "
            "parishioners for what I'm wearing in church', has 17% agree, 78% disagree and 5% other. The page does not "
            "say who answered, how many they were or how they were chosen."
        ),
    },

    "deboer:magdalene": {
        "title": "The Gospel of Mary: Beyond a Gnostic and a Biblical Mary Magdalene",
        "author": "Esther A. de Boer",
        "category": MODERN,
        "year": 2004,
        "publisher": "T&T Clark",
        "obtain": "Academic libraries. ISBN 978-0-567-08265-0.",
    },

    "hillar:logos": {
        "title": "From Logos to Trinity: The Evolution of Religious Beliefs from Pythagoras to Tertullian",
        "author": "Marian Hillar",
        "category": MODERN,
        "year": 2012,
        "publisher": "Cambridge University Press",
        "urls": {
            "full": "https://www.bethanyipcmm.org/wp-content/uploads/2020/09/"
                    "Hillar-M-2012-From-Logos-to-Trinity-The-Evolution-from-Pythagoras-to-Tertullian-Cambridge.pdf",
        },
    },

    "attridge:essays": {
        "title": "Essays on John and Hebrews",
        "author": "Harold W. Attridge",
        "category": MODERN,
        "year": 2010,
        "publisher": "Mohr Siebeck",
        "obtain": "Academic libraries. ISBN 978-3-16-150tried-8. Mohr Siebeck website.",
    },

    "nongbri:p52": {
        "title": "The Use and Abuse of P52: Papyrological Pitfalls in the Dating of the Fourth Gospel",
        "author": "Brent Nongbri",
        "category": MODERN,
        "year": 2005,
        "publisher": "Harvard Theological Review 98(1), pp. 23-48",
        "obtain": "JSTOR, Cambridge Core. DOI: 10.1017/S0017816005000842.",
    },

    "assmann:searchgod": {
        "title": "The Search for God in Ancient Egypt",
        "author": "Jan Assmann",
        "category": MODERN,
        "year": 2001,
        "publisher": "Cornell University Press",
        "obtain": "Libraries, bookstores. ISBN 978-0-8014-3786-1.",
    },

    "epigraphicsurvey:luxor": {
        "title": "Reliefs and Inscriptions at Luxor Temple, Volume 1: The Festival Procession of Opet in the Colonnade Hall",
        "author": "Epigraphic Survey (Oriental Institute)",
        "category": MODERN,
        "year": 1994,
        "publisher": "Oriental Institute Publications (OIP 112)",
        "urls": {
            "full": "https://isac.uchicago.edu/sites/default/files/uploads/shared/docs/oip112.pdf",
        },
        "note": "Free PDF from Oriental Institute. OIP 112.",
    },

    "harnack:mission": {
        "title": "The Mission and Expansion of Christianity in the First Three Centuries",
        "author": "Adolf von Harnack",
        "category": MODERN,
        "year": 1908,
        "publisher": "Williams & Norgate (2nd English ed.)",
        "urls": {
            "vol1": "https://archive.org/download/missionexpansion01harn/missionexpansion01harn_djvu.txt",
            "vol2": "https://archive.org/download/missionexpansion02harn/missionexpansion02harn_djvu.txt",
        },
        "note": "Public domain. James Moffatt translation. Archive.org DjVu text.",
    },

    "harnack:marcion": {
        "title": "Marcion: The Gospel of the Alien God",
        "author": "Adolf von Harnack",
        "category": MODERN,
        "year": 1924,
        "publisher": "J. C. Hinrichs (German); English trans. Labyrinth Press, 1990",
        "obtain": "Academic libraries. English translation: John E. Steely and Lyle D. Bierma (1990). ISBN 978-0-939464-16-0.",
    },

    "stark:rise": {
        "title": "The Rise of Christianity: A Sociologist Reconsiders History",
        "author": "Rodney Stark",
        "category": MODERN,
        "year": 1996,
        "publisher": "Princeton University Press",
        "obtain": "Widely available. ISBN 978-0-06-067701-5. Libraries, bookstores.",
    },

    "friesen:imperial": {
        "title": "Imperial Cults and the Apocalypse of John: Reading Revelation in the Ruins",
        "author": "Steven J. Friesen",
        "category": MODERN,
        "year": 2001,
        "publisher": "Oxford University Press",
        "obtain": "Academic libraries. ISBN 978-0-19-513153-4.",
    },

    "harland:associations": {
        "title": "Associations, Synagogues, and Congregations: Claiming a Place in Ancient Mediterranean Society",
        "author": "Philip A. Harland",
        "category": MODERN,
        "year": 2003,
        "publisher": "Fortress Press",
        "obtain": "Academic libraries. ISBN 978-0-8006-3609-6.",
    },

    "zias:crucified": {
        "title": "The Crucified Man from Giv'at ha-Mivtar: A Reappraisal",
        "author": "Joseph Zias and Eliezer Sekeles",
        "category": MODERN,
        "year": 1985,
        "publisher": "Israel Exploration Journal 35, pp. 22-27",
        "obtain": "JSTOR (Israel Exploration Journal 35.1) or academic libraries.",
    },

    "pelegbarkat:herodian": {
        "title": "The Temple Mount Excavations in Jerusalem 1968-1978 Directed by Benjamin Mazar. Final Reports, Volume V: Herodian Architectural Decoration and King Herod's Royal Portico",
        "author": "Orit Peleg-Barkat",
        "category": MODERN,
        "year": 2017,
        "publisher": "Israel Exploration Society / Hebrew University",
        "obtain": "Academic libraries. Qedem Monograph 57. Israel Exploration Society.",
    },

    "hirschfeld:ramathanadiv": {
        "title": "Ramat Hanadiv Excavations: Final Report of the 1984-1998 Seasons",
        "author": "Yizhar Hirschfeld",
        "category": MODERN,
        "year": 2000,
        "publisher": "Israel Exploration Society",
        "obtain": "Academic libraries. Published by IES, Jerusalem.",
    },

    "henten:dragon-myth": {
        "title": "Dragon Myth and Imperial Ideology in Revelation 12-13",
        "author": "Jan Willem van Henten",
        "category": MODERN,
        "year": 2006,
        "publisher": "The Reality of Apocalypse, pp. 181-203, Society of Biblical Literature",
        "urls": {
            "full": "https://dare.uva.nl/search?identifier=72eab9e8-576a-4cfb-9299-5b632caf3029",
        },
    },

    "mitchell:hypsistos": {
        "title": "Further Thoughts on the Cult of Theos Hypsistos",
        "author": "Stephen Mitchell",
        "category": MODERN,
        "year": 2010,
        "publisher": "One God: Pagan Monotheism in the Roman Empire, pp. 167-208, Cambridge University Press",
        "obtain": "Cambridge Core, chapter DOI 10.1017/CBO9780511730115.010; academic libraries.",
    },

    "engelmann:kyme": {
        "title": "Die Inschriften von Kyme",
        "author": "Helmut Engelmann (ed.)",
        "category": MODERN,
        "year": 1976,
        "publisher": "Rudolf Habelt, Inschriften griechischer Stadte aus Kleinasien 5",
        "obtain": "Academic libraries. The Isis aretalogy is inscription 41.",
    },

    "higgins:divine-mothers": {
        "title": "Divine Mothers: The Influence of Isis on the Virgin Mary in Egyptian Lactans-Iconography",
        "author": "Sabrina Higgins",
        "category": MODERN,
        "year": 2012,
        "publisher": "Journal of the Canadian Society for Coptic Studies 3-4, pp. 71-90",
        "urls": {
            "abstract": "https://www.lockwoodonlinejournals.com/index.php/jcscs/article/view/99/0",
        },
    },

    "met:isis-horus": {
        "title": "Isis and Horus",
        "author": "The Metropolitan Museum of Art",
        "category": MODERN,
        "publisher": "Collection object 23.6.9",
        "urls": {
            "record": "https://www.metmuseum.org/art/collection/search/570700",
        },
    },

    "bm:isis-horus": {
        "title": "Figure of Isis Nursing Horus",
        "author": "The British Museum",
        "category": MODERN,
        "publisher": "Collection object EA60750",
        "urls": {
            "record": "https://www.britishmuseum.org/collection/object/Y_EA60750",
        },
    },

    "bm:typhon": {
        "title": "Black-Figure Situla Depicting Typhon",
        "author": "The British Museum",
        "category": MODERN,
        "publisher": "Collection object 1888,0208.1",
        "urls": {
            "record": "https://www.britishmuseum.org/collection/object/G_1888-0208-1",
        },
    },

    "iversen:obelisks-in-exile": {
        "title": "Obelisks in Exile, Volume 1: The Obelisks of Rome",
        "author": "Erik Iversen",
        "category": MODERN,
        "year": 1968,
        "publisher": "G. E. C. Gad, Copenhagen",
        "obtain": "Academic libraries. The standard history of each obelisk in Rome; the Vatican obelisk chapter covers the Alexandrian dedication, Caligula's transport, the circus, and the 1586 move.",
    },

    "toynbee:shrine-of-st-peter": {
        "title": "The Shrine of St. Peter and the Vatican Excavations",
        "author": "Jocelyn M. C. Toynbee and John B. Ward-Perkins",
        "category": MODERN,
        "year": 1956,
        "publisher": "Longmans, Green, London",
        "obtain": "Academic libraries or Internet Archive. The standard account of the 1940-1949 excavations under St Peter's, the necropolis, the circus, and the shrine beneath the high altar.",
    },

    "weitzmann:age-of-spirituality": {
        "title": "Age of Spirituality: Late Antique and Early Christian Art, Third to Seventh Century",
        "author": "Kurt Weitzmann (ed.)",
        "category": MODERN,
        "year": 1979,
        "publisher": "Metropolitan Museum of Art, New York",
        "obtain": "Free PDF from the Metropolitan Museum of Art (MetPublications); pages 531-532 on the Christ-Helios mosaic of the tomb of the Julii.",
    },

    "kantorowicz:laudes-regiae": {
        "title": "Laudes Regiae: A Study in Liturgical Acclamations and Mediaeval Ruler Worship",
        "author": "Ernst H. Kantorowicz",
        "category": MODERN,
        "year": 1946,
        "publisher": "University of California Press, Berkeley",
        "obtain": "Academic libraries. The study of the Christus vincit acclamation as a royal and imperial acclamation.",
    },

    "shaw:myth-neronian-persecution": {
        "title": "The Myth of the Neronian Persecution",
        "author": "Brent D. Shaw",
        "category": MODERN,
        "year": 2015,
        "publisher": "Journal of Roman Studies 105, pp. 73-100",
        "obtain": "Cambridge Core or JSTOR. Argues that Tacitus Annals 15.44 reflects the time of writing rather than the realities of the 60s.",
    },

    "jones:historicity-neronian-persecution": {
        "title": "The Historicity of the Neronian Persecution: A Response to Brent Shaw",
        "author": "Christopher P. Jones",
        "category": MODERN,
        "year": 2017,
        "publisher": "New Testament Studies 63(1), pp. 146-152",
        "obtain": "Cambridge Core. Replies that Chrestiani was already in Latin use and a Christian community of some size was in Rome in the 60s.",
    },

    "intf:liste": {
        "title": "Kurzgefasste Liste der griechischen Handschriften des Neuen Testaments",
        "author": "Institut für Neutestamentliche Textforschung, Universität Münster",
        "category": MODERN,
        "year": 2026,
        "publisher": "New Testament Virtual Manuscript Room, https://ntvmr.uni-muenster.de/liste",
        "obtain": "Online database, open access. Chapter 4 cites it for the dates of the Oxyrhynchus papyri P1-P142, read from the manuscript records on 2026-09-08.",
    },

    "buckler:mama6": {
        "title": "Monumenta Asiae Minoris Antiqua, Volume VI: Monuments and Documents from Phrygia and Caria",
        "author": "W. H. Buckler and W. M. Calder (eds.)",
        "category": MODERN,
        "year": 1939,
        "publisher": "Manchester University Press",
        "obtain": "Academic libraries. Acmonia inscriptions nos. 263 (IGRR IV 656) and 264 (IJO II 168 / CIJ 766) document Julia Severa as imperial-cult high priestess and builder of the synagogue oikos.",
    },

    "lightfoot:clement": {
        "title": "The Apostolic Fathers, Part I: S. Clement of Rome, Volume 2",
        "author": "J. B. Lightfoot",
        "category": MODERN,
        "year": 1890,
        "publisher": "Macmillan",
        "urls": {
            "full": "https://archive.org/download/apostolicfathers0102clem/"
                    "apostolicfathers0102clem_djvu.txt",
        },
        # The locator tries "87. " in a later Polybius reference before the
        # page number on its own line. Match the wording on page 87.
        "passage_hints": {
            "87": [r"father however confines the"],
        },
        "note": "Public domain. The note on 1 Clement 25 (pp. 84-87) reviews "
                "the phoenix in classical, Jewish and patristic writers; page 87 "
                "says Clement confines its symbolism to the resurrection of man. "
                "OCR of the Greek is rough.",
    },

    "martial:epigrams": {
        "title": "Epigrams",
        "author": "Martial",
        "category": ANCIENT,
        "translation": "Walter C. A. Ker (Loeb Classical Library, 1919)",
        "urls": {
            "vol1": "https://archive.org/download/martialepigrams01martiala/"
                    "martialepigrams01martiala_djvu.txt",
        },
        # Ker heads each epigram with a bare Roman numeral, so "VII" stands over
        # epigram 7 of every book, Latin and English alike, and 5.7 is found by
        # its wording.
        "passage_hints": {
            "5.1--2": [r"THIS\s+to\s+thee,\s+Caesar,\s+whether"],
            "5.7": [r"fire\s+renews\s+the\s+Assyrian\s+nest"],
        },
        "note": "Public domain. Volume 1 holds Books 1-7, the Latin facing the "
                "English. Epigram 5.7 likens new Rome to the phoenix renewed by fire.",
    },

    "sozomen:he": {
        "title": "Ecclesiastical History (Historia Ecclesiastica)",
        "author": "Sozomen",
        "category": PATRISTIC,
        "translation": "Chester D. Hartranft (NPNF Ser. 2, Vol. 2, 1890)",
        "urls": {
            "book1": "https://www.newadvent.org/fathers/26021.htm",
        },
        "passage_hints": {
            "1.20--21": [r"Chapter 20\.", r"forthwith be sent into banishment"],
        },
        "section_pattern": r"(?:Book\s+[IVXLC]+|Chapter\s+\d+|\b(\d+)\.\s)",
        "note": "Public domain NPNF Ser. 2, Vol. 2 on New Advent. Book 1 chapters 20-21 record Constantine's banishment decree, Arius's exile, and the death-penalty edict against concealing Arius's books.",
    },

    "philostorgius:he": {
        "title": "Ecclesiastical History (Epitome by Photius)",
        "author": "Philostorgius",
        "category": PATRISTIC,
        "translation": "Edward Walford (1855)",
        "urls": {
            "full": "https://www.tertullian.org/fathers/philostorgius.htm",
        },
        "passage_hints": {
            "1.9--10": [r"CHAP\.\s+9\.", r"Secundus.*bishop of Ptolemais"],
        },
        "section_pattern": r"(?:CHAP\.\s+\d+|Book\s+[IVXLC]+|\b(\d+)\.\s)",
        "note": "Public domain Walford 1855 translation on tertullian.org. Book 1 chapters 9-10 record Secundus of Ptolemais and Theon of Marmarica refusing Nicaea's creed and Secundus departing into exile.",
    },

    "cleanthes:hymn": {
        "title": "Hymn to Zeus",
        "author": "Cleanthes",
        "category": ANCIENT,
        "translation": "E. H. Blakeney (SPCK, 1921)",
        "urls": {
            "full": "https://en.wikisource.org/w/index.php?title=The_Hymn_of_Cleanthes&action=render",
        },
        "passage_hints": {
            "1--2": [r"Most glorious of Immortals"],
            "12--14": [r"therewith Thou dost direct"],
            "20--21": [r"One everlasting Reason in them all"],
        },
        "section_pattern": r"(?:^|\n)\s*(\d+)\s*(?:\n|$)",
        "note": "Public domain Greek text and English translation by E. H. Blakeney (1921) on Wikisource, preserved in Stobaeus, Eclogae 1.1.12 (SVF 1.537).",
    },

    "bruun:ric7": {
        "title": "The Roman Imperial Coinage, Volume VII: Constantine and Licinius, A.D. 313-337",
        "author": "Patrick M. Bruun",
        "category": MODERN,
        "year": 1966,
        "publisher": "Spink & Son, London",
        "urls": {
            "ticinum_7": "https://numismatics.org/ocre/id/ric.7.tic.7.rdf",
            "ticinum_36": "https://numismatics.org/ocre/id/ric.7.tic.36.rdf",
            "ticinum_67": "https://numismatics.org/ocre/id/ric.7.tic.67.rdf",
            "sirmium_31": "https://numismatics.org/ocre/id/ric.7.sir.31.rdf",
            "antioch_49": "https://numismatics.org/ocre/id/ric.7.anch.49.rdf",
            "constantinople_19": "https://numismatics.org/ocre/id/ric.7.cnp.19.rdf",
        },
        "passage_hints": {
            "Ticinum 7": [r"RIC VII Ticinum 7\b"],
            "Ticinum 36": [r"RIC VII Ticinum 36\b"],
            "Ticinum 67": [r"RIC VII Ticinum 67\b"],
            "Sirmium 31": [r"RIC VII Sirmium 31\b"],
            "Antioch 49": [r"RIC VII Antioch 49\b"],
            "Constantinople 19": [r"RIC VII Constantinople 19\b"],
        },
        "note": "Online Coins of the Roman Empire (OCRE, American Numismatic Society) RDF records for Bruun, RIC VII (1966): Ticinum 7 (313-314, AE SOLI INVICTO COMITI), Ticinum 36 (315, AR medallion with Chi-Rho on helmet, p. 364), Ticinum 67 (317-318, AE SOLI INVICTO COMITI), Sirmium 31 (322-323, AV solidus SOLI INVICTO COMITI), Antioch 49 (324-325, AV solidus SOLI COMITI AVG N), and Constantinople 19 (327, AE SPES PVBLIC labarum crowned by Chi-Rho piercing serpent).",
    },

    "jerome:viris": {
        "title": "De Viris Illustribus (On Illustrious Men)",
        "author": "Jerome (Hieronymus)",
        "category": PATRISTIC,
        "translation": "Ernest Cushing Richardson (NPNF Ser. 2, Vol. 3, 1892)",
        "urls": {
            "full": "https://www.newadvent.org/fathers/2708.htm",
        },
        "passage_hints": {
            "11": [r"11\.\s+Philo the Jew", r"placed by us among the ecclesiastical writers"],
        },
        "section_pattern": r"^(\d+)\.\s",
        "note": "Public domain NPNF Ser. 2, Vol. 3 on New Advent. Chapter 11 places Philo of Alexandria among ecclesiastical writers, notes his naming the Therapeutae's dwellings monasteries, and repeats the tradition that he met Peter at Rome under Claudius.",
    },

    "bakhos:risetorah": {
        "title": "The Rise of Torah in Jewish Antiquity (The Posen Library of Jewish Culture and Civilization, Vol. 2)",
        "author": "Carol Bakhos",
        "category": MODERN,
        "year": 2025,
        "publisher": "Yale University Press",
        "obtain": (
            "Guide text at https://www.posenlibrary.com/guide/rise-torah-jewish-antiquity , readable without an "
            "account. It dates the Septuagint, 'the first written translation of the Torah', to the first half of "
            "the third century BCE, calls the Dead Sea Scrolls of the second and first centuries BCE 'the oldest "
            "extant manuscripts of the biblical text', and says the text of the Torah 'was still not totally fixed "
            "in this period'."
        ),
    },

    "bernard:greekkingdoms": {
        "title": "The Greek Kingdoms of Central Asia (History of Civilizations of Central Asia, Vol. 2)",
        "author": "Paul Bernard",
        "category": MODERN,
        "year": 1994,
        "publisher": "UNESCO Publishing",
        "obtain": (
            "Academic libraries. ISBN 92-3-102846-4. A scan of the volume is on archive.org "
            "(history-of-civilizations-of-central-asia-volume-2_202301). Page 102 names 'the last Indo-Greek king "
            "Strato II (A.D. 10)', and page 103 says that between the Chenab and Sutlej rivers 'the Greek power "
            "survived, with Strato II, until A.D. 5-10'. Page 126 gives 'Strato II (c. 55 B.C.)'."
        ),
    },

    "bevan:ptolemaic": {
        "title": "A History of Egypt under the Ptolemaic Dynasty",
        "author": "Edwyn Bevan",
        "category": MODERN,
        "year": 1927,
        "publisher": "Methuen",
        "urls": {
            "full": "https://archive.org/download/in.ernet.dli.2015.279352/"
                    "2015.279352.A-History_djvu.txt",
        },
        "note": "Free to read on archive.org. Page 253 has the diadem put on the "
                "head of Ptolemy V at six years old, and page 261 his enthronement "
                "as a pharaoh at Memphis in November 197 BC. Page 262 names the "
                "acts of grace of his court: taxes abolished or lightened, debts "
                "to the treasury remitted, prisoners set free. Page 315 lists the "
                "sections of the decree of 118 BC, the first of which is an "
                "amnesty for offences before 9 Pharmouthi, and converts that day "
                "to 28 March. Counted from Bevan's own date for the decree of Memphis, "
                "18 Mechir or 27 March 196 BC, that day is 28 April. "
                "The book numbers Ptolemy VIII as Ptolemy VII. The pages were "
                "read from the running heads of the scan.",
        "passage_hints": {
            "253": [r"six-year-old child, the little heir"],
            "261": [r"enthronement as a Pharaoh"],
            "262": [r"perform a number of acts of grace"],
            "315": [r"amnesty for all offences committed in the kingdom"],
        },
    },

    "bakhos:hellenisticperiod": {
        "title": "The Hellenistic Period in History and Memory (The Posen Library of Jewish Culture and Civilization, Vol. 2)",
        "author": "Carol Bakhos",
        "category": MODERN,
        "year": 2025,
        "publisher": "Yale University Press",
        "obtain": (
            "Guide text at https://www.posenlibrary.com/guide/hellenistic-period-history-and-memory , readable "
            "without an account. It says the battle of Ipsus in 301 BCE 'established Ptolemy's control over Syria, "
            "including Judea', that the dynasty 'controlled the region for another century', and that between 202 "
            "and 195 BCE 'Antiochus III established Seleucid control over Syria, including Judea'."
        ),
    },

    "ameling:ijo2": {
        "title": "Inscriptiones Judaicae Orientis, Band II: Kleinasien",
        "author": "Walter Ameling",
        "category": MODERN,
        "year": 2004,
        "publisher": "Mohr Siebeck",
        "urls": {
            "ijo2_37": "https://philipharland.com/greco-roman-associations/183-reserved-seating-in-the-theater-for-goldsmiths-judeans-and-others/",
        },
        "passage_hints": {
            37: [r"Place of the Judeans who are also god", r"τόπος\s+εἰουδέων\s+τῶν\s+καὶ\s+θεοσεβίον"],
            "IJO II 37": [r"Place of the Judeans who are also god", r"τόπος\s+εἰουδέων\s+τῶν\s+καὶ\s+θεοσεβίον"],
        },
        "obtain": (
            "Mohr Siebeck (TSAJ 99, 2004), ISBN 3-16-148196-8. Open-access Greek text and translation of "
            "Miletus theater inscription IJO II 37 (= IMilet 940 = AGRW 183) via Associations in the "
            "Greco-Roman World."
        ),
    },

    "matheson:akeldama2009": {
        "title": "Molecular Exploration of the First-Century Tomb of the Shroud in Akeldama, Jerusalem",
        "author": "Carney D. Matheson et al.",
        "category": MODERN,
        "year": 2009,
        "publisher": "PLoS ONE",
        "doi": "10.1371/journal.pone.0008319",
        "urls": {
            "full": "https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0008319",
        },
        "passage_hints": {
            "e8319": [
                r"degraded shroud textile,\s+with a simple weave",
                r"radiocarbon date of the shroud textile",
            ],
        },
        "obtain": "Open-access article in PLoS ONE 4.12 (2009): e8319, doi:10.1371/journal.pone.0008319.",
    },

    "rpc:1": {
        "title": "Roman Provincial Coinage, Volume I: From the Death of Caesar to the Death of Vitellius (44 BC-AD 69)",
        "author": "Andrew Burnett, Michel Amandry, and Pere Pau Ripollès",
        "category": MODERN,
        "year": 1992,
        "publisher": "British Museum Press and Bibliothèque Nationale",
        "urls": {
            "tyre_4619": "https://rpc.ashmus.ox.ac.uk/coins/1/4619",
        },
        "note": "tyre_4619 points to RPC Online's single-coin page for 4619; expand urls before citing other Tyrian types.",
        "passage_hints": {
            4619: [r"laureate head of Heracles \(Melqart\)", r"Τύρου ἱερᾶς καὶ ἀσύλου"],
            "Tyre 4619": [r"laureate head of Heracles \(Melqart\)", r"Τύρου ἱερᾶς καὶ ἀσύλου"],
        },
        "obtain": (
            "British Museum Press / Bibliothèque Nationale (1992). Open-access coin type records via "
            "Roman Provincial Coinage Online (Ashmolean Museum, University of Oxford), including Tyrian "
            "silver shekel RPC I 4619 (47/46 BC)."
        ),
    },
}


def get_sources_by_category(category):
    """Return all sources matching the given category."""
    return {k: v for k, v in SOURCES.items() if v["category"] == category}


def get_downloadable_sources():
    """Return all sources that have URLs (any category with urls)."""
    return {
        k: v for k, v in SOURCES.items()
        if v.get("urls")
    }


def get_all_keys():
    """Return all bibliography keys."""
    return list(SOURCES.keys())


if __name__ == "__main__":
    import sys

    ancient = get_sources_by_category(ANCIENT)
    patristic = get_sources_by_category(PATRISTIC)
    modern = get_sources_by_category(MODERN)
    downloadable = get_downloadable_sources()

    print(f"Total sources: {len(SOURCES)}")
    print(f"  Ancient:    {len(ancient)}")
    print(f"  Patristic:  {len(patristic)}")
    print(f"  Modern:     {len(modern)}")
    print(f"  Downloadable (have URLs): {len(downloadable)}")

    if "--list" in sys.argv:
        for key, src in SOURCES.items():
            urls = len(src.get("urls", {}))
            status = f"({urls} URLs)" if urls else "(instructions only)"
            print(f"  {key}: {src['title']} {status}")
