import pandas as pd, json

df = pd.read_csv("first_order.csv")
p = lambda c: df["player." + c]

def profile(k):
    return {"name": p(f"name_{k}"), "gender": p(f"gender_{k}"), "gpa": p(f"gpa_{k}"),
            **{f"grade_{i}": p(f"grade_{k}_{i}") for i in range(1, 5)}}

# Columns *_1 / *_2 are display slots; displayed_order says which original profile is in each slot.
swapped = p("displayed_order") == "profile_2,profile_1"
slots = [pd.DataFrame(profile(k)) for k in (1, 2)]
orig_1 = slots[0].where(~swapped, slots[1])
orig_2 = slots[1].where(~swapped, slots[0])

out = pd.concat({"p1": orig_1, "p2": orig_2}, axis=1)
out.columns = [f"{a}_{b}" for a, b in out.columns]  # e.g. p1_name, p2_grade_3
out["pair_id"], out["json_group"] = p("pair_id"), p("json_group")
out["voted_1"] = (p("chosen_profile_index") == "profile_1").astype(int)
out["voted_2"] = 1 - out["voted_1"]

# One row per comparison (pair_id + json_group); sum votes, keep profile info
keys = ["pair_id", "json_group"]
profile_cols = [c for c in out.columns if c not in keys + ["voted_1", "voted_2"]]
assert (out.groupby(keys)[profile_cols].nunique() <= 1).all().all(), "profiles differ within a comparison"
res = out.groupby(keys).agg({**{c: "first" for c in profile_cols}, "voted_1": "sum", "voted_2": "sum"}).reset_index()

records = {}  # json_group -> list of comparisons sorted by pair_id
for r in res.sort_values(["json_group", "pair_id"]).itertuples(index=False):
    d = r._asdict()
    rec = {"pair_id": int(d["pair_id"])}
    for k in (1, 2):
        rec[f"profile_{k}"] = {
            "name": d[f"p{k}_name"], "gender": d[f"p{k}_gender"], "gpa": float(d[f"p{k}_gpa"]),
            "grades": [d[f"p{k}_grade_{i}"] for i in range(1, 5)],
            "votes": int(d[f"voted_{k}"]),
        }
    records.setdefault(str(int(d["json_group"])), []).append(rec)

json.dump(records, open("comparisons.json", "w"), indent=2)
print(sum(map(len, records.values())), "comparisons in", len(records), "groups written")