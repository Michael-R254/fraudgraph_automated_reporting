# Makes one dataset. Run by make_data.py inside Docker:  Rscript generate.R <kind> <seed>
# Claims and links go to /raw. Anything holding or based on the fraud answer goes to /labels.
suppressPackageStartupMessages({library(iFraudSimulator); library(data.table)})
kind <- commandArgs(TRUE)[1]
seed <- as.integer(commandArgs(TRUE)[2])
stopifnot(kind %in% c("network", "no_network"), !is.na(seed))

# How strongly each thing makes fraud more (+) or less (-) likely, in the simulator's order:
# intercept, ClaimAmount, ClaimAge, n1Size, n2Size, NrContractsPH, AgePH, n2.ratioFraud.
# "network" uses the simulator's defaults. "no_network" sets the three network effects to zero.
effects <- list(network    = c(-2.5, 0.2, -0.35, 2, -2, -1.5, -2, 3),
                no_network = c(-2.5, 0.2, -0.35, 0,  0, -1.5, -2, 0))
coefs <- eval(formals(sfnGenerator)$Coefficients)
coefs$Fraud <- effects[[kind]]

# With some seeds the simulator silently wipes every broker, giving only this warning.
# Any other warning is unexpected too, so nothing is saved.
refuse <- function(w) {
  if (grepl("Coercing 'character'", conditionMessage(w))) stop("this seed loses every broker")
  stop("unexpected warning: ", conditionMessage(w))
}
sim <- withCallingHandlers(
  sfnGenerator(TargetPrev = 0.05, NrPH = 10000, Coefficients = coefs, Seed = seed,
               Parallel = TRUE, NrCores = 3, printProgress = FALSE),
  warning = refuse)

claims <- as.data.table(sim$Dt)
stopifnot(abs(mean(!is.na(claims$Broker)) - 0.5) < 0.05)  # about half should have a broker
links <- as.data.table(sim$AdjMatOrig)[, .(ClaimID, party_type = as.character(variable), party = Party)]
answers <- grep("^(Fraud|fraudScore|Criminal|ExpertJudgement|n1.*|n2.*)$", names(claims), value = TRUE)

name <- function(folder, what) sprintf("/%s/%d_%s_%s.csv", folder, seed, kind, what)
fwrite(claims[, setdiff(names(claims), answers), with = FALSE], name("raw", "claims"))
fwrite(links, name("raw", "links"))
fwrite(claims[, c("ClaimID", answers), with = FALSE], name("labels", "answers"))
cat(seed, kind, nrow(claims), "claims,", nrow(links), "links\n")
