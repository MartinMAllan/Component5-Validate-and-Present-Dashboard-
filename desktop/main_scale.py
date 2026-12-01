from theme import THEME


def scale_for(w, h):
    bw, bh = THEME["base_size"]
    return max(0.72, min(2.4, min(w / bw, h / bh)))
