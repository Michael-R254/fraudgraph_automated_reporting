// One node per claim, with the few details an investigator needs when looking at the graph.
UNWIND $rows AS row
MERGE (c:Claim {id: row.ClaimID})
SET c.ContractID = row.ContractID,
    c.ClaimAmountOrig = row.ClaimAmountOrig,
    c.ClaimDate = row.ClaimDate,
    c.ValueCar = row.ValueCar,
    c.Police = row.Police,
    c.source_file = $source_file,
    c.load_id = $load_id
