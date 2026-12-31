"""Additional paired, whole-episode camera perturbations for R5 validation."""

from validation.t01.vision import perturb as visual_v1


def perturb(rgb, arm, view):
    if arm == "teal26_contrast35":
        return visual_v1(visual_v1(rgb, "teal26", view), "contrast35", view)
    if arm == "teal26_white":
        image = visual_v1(rgb, "teal26", view)
        x, y = view["distractor_xy"]
        image[y - 2 : y + 2, x - 13 : x + 13] = (242, 242, 242)
        return image
    return visual_v1(rgb, arm, view)
