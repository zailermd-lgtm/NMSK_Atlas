"""Structures added to the two Base pages after Q308, one row per round (Q549).

test_q293 and test_q296 add up what each round put on the pages and compare it with the structure count of the pose rig, so
a structure that is lost or added without its rig entry shows. A round that adds structures adds its row here."""
LATER = {
    "base_m": {"opponens digiti minimi split, hand / foot (a9ffce04)": 2, "Q365 nerves (b6c736e1)": 8,
               "Q529 lumbar roots L1-L4, posterior cutaneous nerve of the forearm (9bdebef3)": 9},
    "base_f": {"opponens digiti minimi split, hand / foot (a9ffce04)": 2, "Q336 vulva skin (743874af)": 1,
               "Q358 perineal skin patch (10165e2e)": 1, "Q365 nerves (b6c736e1)": 11,
               "Q529 lumbar roots L1-L4, posterior cutaneous nerve of the forearm (9bdebef3)": 10},
}


def later(key: str) -> int:
    return sum(LATER.get(key, {}).values())          # the frozen pages got nothing after Q308
