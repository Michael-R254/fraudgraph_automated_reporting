"""Describes how providers are connected, before any fraud answer is used.

Run it:  uv run python -m fraudai.ingest.profile
"""

import pandas as pd

from fraudai.ingest.load import DIAGNOSES, PHYSICIANS, PROCEDURES, load


def patient_links(claims: pd.DataFrame) -> pd.DataFrame:
    """One row for each provider and patient who have at least one claim together."""
    return claims[["Provider", "BeneID"]].drop_duplicates().rename(columns={"BeneID": "link"})


def physician_links(claims: pd.DataFrame) -> pd.DataFrame:
    """One row for each provider and physician, in any role. Blank physicians link nothing."""
    long = claims.melt("Provider", PHYSICIANS, value_name="link")
    return long[["Provider", "link"]].dropna().drop_duplicates()


def shared_pairs(links: pd.DataFrame) -> pd.DataFrame:
    """Each pair of providers with something in common, and how many they share."""
    both = links.merge(links, on="link", suffixes=("_a", "_b"))
    both = both[both["Provider_a"] < both["Provider_b"]]  # list each pair once
    return both.groupby(["Provider_a", "Provider_b"]).size().rename("shared").reset_index()


def home_area(claims: pd.DataFrame, patients: pd.DataFrame) -> pd.DataFrame:
    """State and county where most of a provider's patients live. Ties go to the lowest code."""
    links = patient_links(claims).merge(
        patients[["BeneID", "State", "County"]], left_on="link", right_on="BeneID"
    )
    counts = links.groupby(["Provider", "State", "County"]).size().rename("n").reset_index()
    counts = counts.sort_values(["n", "State", "County"], ascending=[False, True, True])
    return counts.drop_duplicates("Provider").set_index("Provider")[["State", "County"]]


def repeat_gaps(claims: pd.DataFrame) -> pd.DataFrame:
    """Claims whose patient already had a claim with exactly the same codes.

    days: how long since the previous matching claim. Claims with no diagnosis are left out,
    because two blanks are not a match.
    """
    coded = claims[claims[DIAGNOSES].notna().any(axis=1)].copy()
    codes = coded[DIAGNOSES + PROCEDURES].fillna("").to_numpy()
    n = len(DIAGNOSES)
    coded["codes"] = [
        "|".join(sorted(filter(None, row[:n]))) + "/" + "|".join(sorted(filter(None, row[n:])))
        for row in codes
    ]
    coded = coded.sort_values(["BeneID", "codes", "ClaimStartDt", "ClaimID"])
    previous = coded.groupby(["BeneID", "codes"])[["ClaimStartDt", "Provider"]].shift()
    coded["days"] = (coded["ClaimStartDt"] - previous["ClaimStartDt"]).dt.days
    coded["same_provider"] = coded["Provider"] == previous["Provider"]
    return coded.loc[coded["days"].notna(), ["ClaimID", "Provider", "days", "same_provider"]]


def describe_sharing(name: str, links: pd.DataFrame, home: pd.DataFrame) -> None:
    providers_each = links.groupby("link").size()
    pairs = shared_pairs(links)
    connected = pd.concat([pairs["Provider_a"], pairs["Provider_b"]]).nunique()
    a, b = (home.loc[pairs[side]].reset_index(drop=True) for side in ("Provider_a", "Provider_b"))
    same_state = a["State"] == b["State"]
    same_county = same_state & (a["County"] == b["County"])
    weight = pairs["shared"]
    print(f"\n{name}")
    print(f"  Total: {len(providers_each):,}")
    print(f"  Seen at 2 or more providers: {(providers_each > 1).mean():.1%}")
    print(f"  Most providers for one: {providers_each.max()}")
    print(f"  Providers connected to another: {connected / links['Provider'].nunique():.1%}")
    print(f"  Connected pairs: {len(pairs):,}")
    print(f"  Shared per pair: median {weight.median():.0f}, highest {weight.max():,}")
    for least in (2, 10, 50):
        print(f"  Pairs sharing {least} or more: {(weight >= least).sum():,}")
    print(
        f"  Pairs with the same home county: {same_county.mean():.1%}, state {same_state.mean():.1%}"
    )
    print(
        f"  Sharing within a home county: {weight[same_county].sum() / weight.sum():.1%}, "
        f"state {weight[same_state].sum() / weight.sum():.1%}"
    )


def main() -> None:
    data = load()
    claims, home = data.claims, home_area(data.claims, data.patients)

    size = claims.groupby("Provider").size().sort_values(ascending=False)
    print("Claims per provider")
    print(
        f"  Median {size.median():.0f}, highest {size.max():,}, 5 or fewer: {(size <= 5).mean():.1%}"
    )
    print(f"  Share held by the largest 10%: {size.head(len(size) // 10).sum() / size.sum():.1%}")

    describe_sharing("Patients", patient_links(claims), home)
    describe_sharing("Physicians", physician_links(claims), home)

    repeats = repeat_gaps(claims)
    print("\nClaims repeating an earlier claim (same patient, exactly the same codes)")
    for days in (0, 7, 30):
        near = repeats[repeats["days"] <= days]
        print(
            f"  Within {days} days: {len(near):,} ({len(near) / len(claims):.2%} of claims), "
            f"same provider {near['same_provider'].mean():.1%}, "
            f"providers involved {near['Provider'].nunique():,}"
        )


if __name__ == "__main__":
    main()
