import pandas as pd
import minwon as m
import os

# file = "./민원현황목록_민원처리대장_20251230045746.xlsx"
file = "./minwon_raw_data.xlsx"
preprocessor = m.MinwonPreprocessor(file)
# preprocessor.process()
preprocessor.process_merged()
preprocessor.process_reception_dept()
preprocessor.process_grping_dept2()
preprocessor.process_grping2()
# preprocessor.process_satisfaction2()

df = preprocessor.getDataFrame()

df = df.rename(columns={"제보고발성/갑질피해신고_유형":"제보갑질_유형","제보고발성/갑질피해신고_피신고자정보":"제보갑질_피신고자","제보고발성/갑질피해신고_근무처":"제보갑질_피신고자근무처"})

df['민원유형'] = df['민원유형'].str.strip()

df = df.set_index('접수번호')

if os.path.exists("minwon_processed.xlsx"):
    os.remove("minwon_processed.xlsx")

with pd.ExcelWriter("minwon_processed.xlsx") as writer:
    df.to_excel(writer, sheet_name="minwon_processed")
