"""The public files the backbone is built from. Every URL was fetched and checked on 2026-12-06."""

SOURCES = [
    {"name": "onet", "file": "db_31_0_text.zip",
     "url": "https://www.onetcenter.org/dl_files/database/db_31_0_text.zip",
     "version": "O*NET 31.0 text files", "license": "CC BY 4.0 (O*NET Resource Center)"},
    {"name": "btos_subsector", "file": "Subsector.xlsx",
     "url": "https://www.census.gov/hfp/btos/downloads/Subsector.xlsx",
     "version": "BTOS subsector estimates, latest periods through 202624",
     "license": "US Census Bureau, public domain"},
    {"name": "cbp_us", "file": "cbp23us.zip",
     "url": "https://www2.census.gov/programs-surveys/cbp/datasets/2023/cbp23us.zip",
     "version": "County Business Patterns 2023 (NAICS 2017), US totals by detailed industry",
     "license": "US Census Bureau, public domain"},
    {"name": "ec_sumu", "file": "EC2200SIZESUMU.zip",
     "url": "https://www2.census.gov/programs-surveys/economic-census/data/2022/sector00/EC2200SIZESUMU.zip",
     "version": "2022 Economic Census, single unit and multiunit firms (ECNSIZE2022)",
     "license": "US Census Bureau, public domain"},
    {"name": "ec_concen", "file": "EC2200SIZECONCEN.zip",
     "url": "https://www2.census.gov/programs-surveys/economic-census/data/2022/sector00/EC2200SIZECONCEN.zip",
     "version": "2022 Economic Census, concentration of largest firms",
     "license": "US Census Bureau, public domain"},
    {"name": "naics_concordance", "file": "2022_to_2017_NAICS.xlsx",
     "url": "https://www.census.gov/naics/concordances/2022_to_2017_NAICS.xlsx",
     "version": "NAICS 2022 to 2017 concordance", "license": "US Census Bureau, public domain"},
    {"name": "naics_codes", "file": "2-6 digit_2022_Codes.xlsx",
     "url": "https://www.census.gov/naics/2022NAICS/2-6%20digit_2022_Codes.xlsx",
     "version": "NAICS 2022 code list", "license": "US Census Bureau, public domain"},
]

# Only for the optional pandas step (python -m backbone.fetch --workers). About 600 MB.
WORKER_SOURCES = [
    {"name": "acs_pums_2024", "file": "csv_pus.zip",
     "url": "https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pus.zip",
     "version": "ACS 2024 1-year person-level PUMS (CSV, parts a and b)",
     "license": "US Census Bureau, public domain"},
    {"name": "acs_pums_dictionary_2024", "file": "PUMS_Data_Dictionary_2024.csv",
     "url": "https://www2.census.gov/programs-surveys/acs/tech_docs/pums/data_dict/PUMS_Data_Dictionary_2024.csv",
     "version": "ACS PUMS 2024 data dictionary", "license": "US Census Bureau, public domain"},
]
