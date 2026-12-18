# R and the simulator, both fixed to exact versions. Used only to make the data.
FROM rocker/r2u@sha256:cba79a1ae43bc489581624a88d70944e33038b7997c6d58776fc41073c275360
RUN Rscript -e 'install.packages(c("remotes","data.table","doParallel","ggplot2","Matrix","doSNOW","Hmisc","htmlTable","igraph","randomNames","gridExtra","copula","magrittr","lubridate","plyr","foreach"))'
RUN Rscript -e 'remotes::install_github("BavoDC/iFraudSimulator@4a27c1c51d936c448b5686b3075c5d8629ee63c8", upgrade="never", build_vignettes=FALSE); library(iFraudSimulator)'
COPY generate.R /generate.R
