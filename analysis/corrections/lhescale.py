
import warnings
import numpy as np
import awkward as ak


def _print_scale_diagnostics(events, lhe_weights):
    """Print diagnostics for raw LHEScaleWeight values and ratios."""

    print("\n" + "=" * 80)
    print("LHEScaleWeight diagnostic")

    # Print dataset metadata if available.
    metadata = getattr(events, "metadata", None)
    if metadata:
        print("Dataset:", metadata.get("dataset", "unknown"))

    # Convert the event-by-event array to NumPy for numerical diagnostics.
    try:
        arr = ak.to_numpy(lhe_weights)
    except Exception as exc:
        print("Could not convert LHEScaleWeight to NumPy:", exc)
        print("Array type:", type(lhe_weights))
        print("Array fields:", getattr(lhe_weights, "fields", None))
        return

    if arr.ndim != 2:
        print("Unexpected array dimensions:", arr.shape)
        print("Expected a 2D array: (number of events, number of weights)")
        return

    print("Array shape:", arr.shape)

    if arr.shape[0] == 0:
        print("No events to inspect.")
        print("=" * 80)
        return

    print("All values finite:", np.isfinite(arr).all())

    # Inspect each weight independently.
    for i in range(arr.shape[1]):
        x = arr[:, i]
        finite = np.isfinite(x)
        xf = x[finite]

        if len(xf) == 0:
            print(f"Index {i}: no finite values")
            continue

        print(
            f"Index {i}: "
            f"min={np.min(xf):.6g}, "
            f"p01={np.quantile(xf, 0.01):.6g}, "
            f"median={np.median(xf):.6g}, "
            f"p99={np.quantile(xf, 0.99):.6g}, "
            f"max={np.max(xf):.6g}, "
            f"zeros={np.count_nonzero(x == 0)}, "
            f"nonfinite={np.count_nonzero(~finite)}"
        )

    # Index 4 is the nominal central scale weight for the
    # nine-point scale-variation convention in the docstring.
    if arr.shape[1] != 9:
        print(
            f"Expected 9 weights for this diagnostic, "
            f"but found {arr.shape[1]}."
        )
        print("=" * 80)
        return

    nom = arr[:, 4]
    print("\nCentral LHEScaleWeight distribution:")
    
    for threshold in [2, 5, 10, 100, 1000]:
        count = np.count_nonzero(np.abs(nom) > threshold)
        print(
            f"|central weight| > {threshold:4}: "
            f"{count}/{len(nom)} events"
        )
    
    print(
        "Mean central weight:", np.mean(nom),
        "Median central weight:", np.median(nom),
        "Sum central weights:", np.sum(nom),
    )

    print("\nCentral weight (index 4):")
    print("Exactly zero:", np.count_nonzero(nom == 0))
    print("Absolute value < 1e-6:", np.count_nonzero(np.abs(nom) < 1e-6))
    print("Absolute value < 1e-3:", np.count_nonzero(np.abs(nom) < 1e-3))

    # Avoid dividing by zero, near-zero, or non-finite central values.
    valid = np.isfinite(nom) & (np.abs(nom) >= 1e-6)

    print(
        f"Events included in ratio diagnostics: "
        f"{np.count_nonzero(valid)}/{len(nom)}"
    )

    if not np.any(valid):
        print("No valid central weights; cannot calculate ratios.")
        print("=" * 80)
        return

    # Report the exact ratios used by the current implementation,
    # plus the combined variations for comparison.
    for i in [0, 1, 3, 5, 7, 8]:
        ratio = arr[valid, i] / nom[valid]
        finite_ratio = ratio[np.isfinite(ratio)]

        if len(finite_ratio) == 0:
            print(f"Ratio index {i}/4: no finite ratios")
            continue

        print(
            f"Ratio index {i}/4: "
            f"min={np.min(finite_ratio):.6g}, "
            f"median={np.median(finite_ratio):.6g}, "
            f"p99={np.quantile(finite_ratio, 0.99):.6g}, "
            f"max={np.max(finite_ratio):.6g}, "
            f"|ratio| > 10: {np.count_nonzero(np.abs(finite_ratio) > 10)}, "
            f"|ratio| > 100: {np.count_nonzero(np.abs(finite_ratio) > 100)}, "
            f"nonfinite={np.count_nonzero(~np.isfinite(ratio))}"
        )

    # Show a few events with the largest absolute ratios.
    # This helps identify pathological events without printing everything.
    with np.errstate(divide="ignore", invalid="ignore"):
        ratios = arr[:, [0, 1, 3, 5, 7, 8]] / nom[:, None]

    ratios[~np.isfinite(ratios)] = np.nan
    abs_ratios = np.abs(ratios)
    abs_ratios[~np.isfinite(abs_ratios)] = -np.inf

    max_ratio_per_event = np.max(abs_ratios, axis=1)
    worst_events = np.argsort(max_ratio_per_event)[-5:][::-1]

    print("\nFive events with the largest absolute ratios:")
    for event_idx in worst_events:
        print(
            f"Event index {event_idx}: "
            f"central={nom[event_idx]:.6g}, "
            f"weights={arr[event_idx].tolist()}, "
            f"max_abs_ratio={max_ratio_per_event[event_idx]:.6g}"
        )

    print("=" * 80 + "\n")


def add_scalevar_weight(events, weights_container, variation="nominal"):
    """
    Add LHEScaleWeight variations.

    variation="diagnostic" prints diagnostics and returns without
    modifying the weights container.
    """

    lhe_weights = events.LHEScaleWeight

    # Diagnostic mode: inspect the raw values without registering weights.
    if variation == "diagnostic":
        _print_scale_diagnostics(events, lhe_weights)
        return

    nom = np.ones(len(weights_container.weight()))

    if variation == "nominal":
        if len(lhe_weights) > 0:
            if len(lhe_weights[0]) == 9:
                nom = lhe_weights[:, 4]

                weights_container.add(
                    "scalevar_muR",
                    nom,
                    lhe_weights[:, 1] / nom,
                    lhe_weights[:, 7] / nom,
                )
                weights_container.add(
                    "scalevar_muF",
                    nom,
                    lhe_weights[:, 3] / nom,
                    lhe_weights[:, 5] / nom,
                )
                weights_container.add(
                    "scalevar_muR_muF",
                    nom,
                    lhe_weights[:, 0],
                    lhe_weights[:, 8],
                )

            elif len(lhe_weights[0]) > 1:
                print(
                    "Scale variation vector has length ",
                    len(lhe_weights[0]),
                )

        else:
            warnings.warn(
                "LHE scale variation weights are not available, "
                "put nominal weights"
            )
            weights_container.add("scalevar_muR", nom, nom, nom)
            weights_container.add("scalevar_muF", nom, nom, nom)
            weights_container.add("scalevar_muR_muF", nom, nom, nom)

    else:
        weights_container.add("scalevar_3pt", nom)
