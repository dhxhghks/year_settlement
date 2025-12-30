import pandas as pd
import os
import math
import glob
import re

xlsx_files = glob.glob('./data/*.xlsx')

minwon = None
for file in xlsx_files:
    print(file)
    df = pd.read_excel(file, sheet_name = 0, header=[0,1])
    c = []
    for f1, f2 in df.columns:
        tmp = f'{f1}'
        if f2.startswith('Unnamed') == False:
            tmp = f'{f1}_{f2}'
        c.append(''.join(tmp.split()))
    df.columns = c
    
    if minwon is None:
        minwon = df
    else:
        minwon = pd.concat([minwon, df], axis=0)

minwon['접수일시'] = pd.to_datetime(minwon['접수일시'], errors='coerce')
minwon['처리일자'] = pd.to_datetime(minwon['처리일자'], errors='coerce')
minwon['신청일시'] = pd.to_datetime(minwon['신청일시'], errors='coerce')
minwon['담당부서_2차분류'] = minwon['담당부서_2차분류'].str.replace('.', '·')

minwon = minwon.set_index(keys = ["접수번호"])
minwon = minwon[~minwon.index.duplicated(keep='last')]

# minwon.rename(columns={"협조유형_주관/협조":"협조유형", "협조유형_주관기관(부서)민원번호":"협조유형_민원번호", "제보고발성/갑질피해신고_유형":"제보고발성_갑질피해신고_유형", "제보고발성/갑질피해신고_피신고자정보":"제보고발성_갑질피해신고_피신고자", "제보고발성/갑질피해신고_근무처":"제보고발성_갑질피해신고_근무처"}, inplace=True)

# minwon.rename(columns={"협조유형_주관/협조":"협조유형", "협조유형_주관기관(부서)민원번호":"협조유형_민원번호"}, inplace=True)

# minwon = minwon.rename(columns={"반복민원_종결처리근거문서":"repetition_doc_id","반복민원_대표·모/자민원":"repetition_type", "반복민원_대표·모민원번호":"repetition_parent_id"})

if os.path.exists("minwon_raw_data.xlsx"):
    os.remove("minwon_raw_data.xlsx")

with pd.ExcelWriter("minwon_raw_data.xlsx") as writer:
    minwon.to_excel(writer, sheet_name="minwon_data", index = True)

