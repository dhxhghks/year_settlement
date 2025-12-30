import pandas as pd
import glob
import os
import numpy as np
import math
from pandas.api.types import CategoricalDtype

class MinwonSummary():
    def __init__(self, dataframe, start_date = None, end_date = None):
        self.orig_dataframe = dataframe
        self.start_date = start_date
        self.end_date = end_date
        self.ontime = None
        self.overdue = None
        self.deferred = None

    def month_receipt(self, df=None):
        if df is None:
            df = self.orig_dataframe.copy()
        df = df.set_index('접수번호')
        
        start_date_DT = pd.to_datetime(self.start_date)
        end_date_DT = pd.to_datetime(self.end_date)
        print(f'start_date : {start_date_DT}')
        print(f'end_date : {end_date_DT}')

        # 다운로드 받은 시간도 고려해야됨.
        df_b = df[df['접수일시'] < end_date_DT]
        a = df_b[df_b['처리일자'].isna()]
        b = df_b[df_b['처리일자'] >= end_date_DT]
        not_processed_df = pd.concat([a, b]) # end_date까지 처리되지 않음
        self.ontime = not_processed_df[end_date_DT < not_processed_df['처리완료예정일']]
        _ontime = self.pivot(self.ontime)

        self.overdue = not_processed_df[end_date_DT >= not_processed_df['처리완료예정일']] # TODO: 처리기한 연장 처리, 처리완료예정일 갱신안됨.
        _overdue = self.pivot(self.overdue)

        last_month_receipt_df = df[df['접수일시'] < start_date_DT]
        # 이월 : 이전달까지 접수하여 이번달에 처리 + 아직 처리 안된 건
        processed_not_yet = self.pivot(last_month_receipt_df[last_month_receipt_df['처리일자'].isna()])
        processed_this_month = self.pivot(last_month_receipt_df[last_month_receipt_df['처리일자'] >= start_date_DT])
        
        carry_over = processed_not_yet.add(processed_this_month, fill_value = 0)
        receipt_within = self.pivot(df[df['접수일시'].between(left=start_date_DT, right=end_date_DT, inclusive='left')])

        # receipt_sum = carry_over + receipt_within
        receipt_sum = carry_over.add(receipt_within, fill_value=0)
        
        a = df[df['처리일자'].between(left=start_date_DT, right=end_date_DT, inclusive='left')]
        processed_normal = self.pivot(a[a['처리일자'] <= a['처리완료예정일']])
        self.deferred = a[a['처리일자'] > a['처리완료예정일']]
        _deferred = self.pivot(self.deferred)
        _deferred = _deferred.reindex(receipt_within.index, fill_value=0)
        
        sub_total = processed_normal.add(_deferred, fill_value = 0)

        observance_ratio = np.ceil(((processed_normal / (sub_total)) * 100) * 100) / 100

        sub_total2 = receipt_sum - sub_total

        return pd.DataFrame({"합계":receipt_sum ,"이월":carry_over, "접수":receipt_within, "소계":sub_total, "정상":processed_normal, "지연처리":_deferred, "준수율":observance_ratio, "소계2":sub_total2, "미처리_기한내":_ontime, "미처리_기한초과":_overdue})

    def pivot(self, df):
        df = df.pivot_table(
            index="담당부서_1차분류",
            columns = "합계부서",
            values = "접수부서",
            aggfunc = "count",
            fill_value = 0
        )
        return df.stack()

    def satisfaction(self, df = None):
        if df == None:
            df = self.orig_dataframe.copy()

        start_date_DT = pd.to_datetime(self.start_date)
        end_date_DT = pd.to_datetime(self.end_date)
        processed = df[df['처리일자'].between(left=start_date_DT, right=end_date_DT, inclusive='left')]
        satis_pivot = processed.pivot_table(
            index = ["담당부서_1차분류", "합계부서"],
            columns = "최종만족도",
            values = "처리일자",
            aggfunc = "count",
            fill_value = 0,
            margins = True,
            margins_name = "Total"
        )
        satis = pd.DataFrame(0, index=satis_pivot.index, columns=['매우만족','만족','보통','불만','매우불만','평가없음'])

        for col in satis_pivot.columns:
            satis[col] = satis_pivot[col]

        satis = satis[['매우만족', '만족', '보통', '불만', '매우불만', '평가없음']]
        satis = satis.reset_index()

        satis.fillna(0, inplace=True)        

        # satis["점수"] = satis["매우만족"] * 100 + satis["만족"] * 75 + satis["보통"] * 50 + satis["불만"] * 25
        satis["점수"] = satis["매우만족"] * 100 + satis["만족"] * 85 + satis["보통"] * 70 + satis["불만"] * 55 + satis["매우불만"] * 40
        
        satis["대상건수"] = satis["매우만족"] + satis["만족"] + satis["보통"] + satis["불만"] + satis["매우불만"] + satis["평가없음"]
        satis["소계"] = satis["매우만족"] + satis["만족"] + satis["보통"] + satis["불만"] + satis["매우불만"]

        satis["만족도점수"] = round_up(satis["점수"] / satis["소계"], 1)

        custom_order = ["중소기업정책실", "창업벤처혁신실", "소상공인정책실", "상생협력정책국", "기조실_대변인", "운영지원과_감사실", "지방청_국립공고"]
        satis['합계부서'] = pd.Categorical(satis['합계부서'], custom_order)
        satis = satis.sort_values('합계부서')
        satis = satis.set_index(['담당부서_1차분류','합계부서'])

        satis = satis[["대상건수", "평가없음", "소계", "매우만족", "만족", "보통", "불만", "매우불만", "만족도점수"]]

        return satis

    def satis_detail(self, df, order):

        satis_detail_ = df.pivot_table(
            index = ["grp1", "grp2"],
            columns = "최종만족도",
            values = "처리일자",
            aggfunc = "count",
            margins = True,
            margins_name = "Total"
        )

        satis_detail = pd.DataFrame(index=satis_detail_.index, columns=['매우만족','만족','보통','불만','매우불만','평가없음'])
        for col in satis_detail_.columns:
            satis_detail[col] = satis_detail_[col]

        satis_detail = satis_detail[['매우만족','만족','보통','불만','매우불만','평가없음',]]
        satis_detail = satis_detail.reset_index()
        satis_detail['grp1'] = pd.Categorical(satis_detail['grp1'], order)
        satis_detail = satis_detail.sort_values(['grp1','grp2'])
        satis_detail = satis_detail.set_index(['grp1','grp2'])

        satis_detail.fillna(0, inplace=True)
        # satis_detail["점수"] = satis_detail["매우만족"] * 100 + satis_detail["만족"] * 75 + satis_detail["보통"] * 50 + satis_detail["불만"] * 25
        satis_detail["점수"] = satis_detail["매우만족"] * 100 + satis_detail["만족"] * 85 + satis_detail["보통"] * 70 + satis_detail["불만"] * 55 + satis_detail["매우불만"] * 40
        satis_detail["count"] = satis_detail["매우만족"] + satis_detail["만족"] + satis_detail["보통"] + satis_detail["불만"] + satis_detail["매우불만"]
        satis_detail["만족도"] = round_up(satis_detail["점수"] / satis_detail["count"], 1)
        # satis_detail["만족도"] = round_up(satis_detail["만족도"], 1)

        return satis_detail

    def process_detail(self, df, order):

        process_detail_ = df.pivot_table(
            index = ["grp1", "grp2"],
            columns = "처리기간준수",
            values = "접수번호",
            aggfunc = "count",
            margins = True,
            margins_name = "소계"
        )

        # 예를 들어 기간초과가 없을 경우 기간초과 필드를 유지해준다.
        process_detail = pd.DataFrame(index=process_detail_.index, columns=['기간내','기간초과'])
        for col in process_detail_.columns:
            process_detail[col] = process_detail_[col]

        process_detail = process_detail.reset_index()

        process_detail['grp1'] = pd.Categorical(process_detail['grp1'], order)
        process_detail = process_detail.sort_values(['grp1','grp2'])
        process_detail = process_detail.set_index(['grp1','grp2'])

        return process_detail

    def process_detail_and_satis(self, df):
        custom_order = ["중소기업정책실","창업벤처혁신실","소상공인정책실","상생협력정책국","기획조정실","옴부즈만지원단","대변인","감사관","운영지원과","지방청","학교"]

        satis = self.satis_detail(df, custom_order)
        process = self.process_detail(df, custom_order)
        
        processing_detail = pd.merge(satis, process, left_index=True, right_index=True, how='inner')
        processing_detail['소계2'] = processing_detail['매우만족'] + processing_detail['만족'] + processing_detail['보통'] +  processing_detail['불만'] + processing_detail['매우불만']
        processing_detail['준수율'] = round_up(processing_detail['기간내'] / processing_detail['소계'] * 100, 1)
        processing_detail = processing_detail[['소계','기간내','기간초과','준수율','소계2','매우만족','만족','보통','불만','매우불만','만족도']]

        return processing_detail

def round_up(series, decimals):
    factor = 10 ** decimals
    return np.ceil(series * factor) / factor        
    
class MinwonPreprocessor():
    def __init__(self, file_path):
        self.file = file_path
        self.df = None
        
    def process(self):
        self.df = pd.read_excel(self.file, sheet_name = 0, header=[0,1])
        c = []
        for f1, f2 in self.df.columns:
            tmp = f'{f1}'
            if f2.startswith('Unnamed') == False:
                tmp = f'{f1}_{f2}'
            c.append(''.join(tmp.split()))
        self.df.columns = c
        # self.df = self.df.set_index(keys=["접수번호"])
        self.df = self.df.rename(columns={"민원처리기한_설정된처리일":"설정된처리일", "민원처리기한_처리완료예정일":"처리완료예정일", "민원처리기한_처리잔여일":"처리잔여일"})
        self.df = self.df.rename(columns={"반복민원_종결처리근거문서":"repetition_doc_id","반복민원_대표·모/자민원":"repetition_type", "반복민원_대표·모민원번호":"repetition_parent_id"})
        self.df = self.df.rename(columns={"협조유형_주관/협조":"협조유형", "협조유형_주관기관(부서)민원번호":"협조유형_민원번호"})
        
        self.df['최종만족도'].fillna('평가없음', inplace=True)

        self.df['접수일시'] = pd.to_datetime(self.df['접수일시'], errors='coerce')
        self.df['처리일자'] = pd.to_datetime(self.df['처리일자'], errors='coerce')
        self.df['신청일시'] = pd.to_datetime(self.df['신청일시'], errors='coerce')
        self.df['처리완료예정일'] = pd.to_datetime(self.df['처리완료예정일'], errors='coerce')
        self.df['처리기간준수'] = np.where(self.df['처리일자'].notna() & (self.df['처리일자'] < self.df['처리완료예정일']), '기간내','기간초과')
        self.df['담당부서_2차분류'] = self.df['담당부서_2차분류'].str.replace('.', '·')

        bins = [0, 5, 10, 15, 20, float('inf')]
        labels = ['5일이내', '5-10일', '11-15일', '16-20일', '20일이상']
        self.df['처리기간_그룹'] = pd.cut(self.df['처리기간'], bins=bins, labels=labels, right=False)

        return self.df

    def process_merged(self):
        self.df = pd.read_excel(self.file, sheet_name = 0, header = [0])
        
        # self.df = self.df.set_index(keys=["접수번호"])
        self.df = self.df.rename(columns = {"민원처리기한_설정된처리일":"설정된처리일", "민원처리기한_처리완료예정일":"처리완료예정일", "민원처리기한_처리잔여일":"처리잔여일"})
        self.df = self.df.rename(columns={"반복민원_종결처리근거문서":"repetition_doc_id","반복민원_대표·모/자민원":"repetition_type", "반복민원_대표·모민원번호":"repetition_parent_id"})
        self.df = self.df.rename(columns={"협조유형_주관/협조":"협조유형", "협조유형_주관기관(부서)민원번호":"협조유형_민원번호"})
        
        self.df['최종만족도'].fillna('평가없음', inplace=True)
        self.df['민원종류'].fillna('-', inplace=True)
        
        self.df['접수일시'] = pd.to_datetime(self.df['접수일시'], errors='coerce')
        self.df['처리일자'] = pd.to_datetime(self.df['처리일자'], errors='coerce')
        self.df['신청일시'] = pd.to_datetime(self.df['신청일시'], errors='coerce')
        self.df['처리완료예정일'] = pd.to_datetime(self.df['처리완료예정일'], errors='coerce')
        self.df['처리기간준수'] = np.where(self.df['처리일자'].notna() & (self.df['처리일자'] < self.df['처리완료예정일']), '기간내','기간초과')        
        bins = [0, 5, 10, 15, 20, float('inf')]
        labels = ['5일이내', '5-10일', '11-15일', '16-20일', '20일이상']
        self.df['처리기간_그룹'] = pd.cut(self.df['처리기간'], bins=bins, labels=labels, right=False)

        return self.df

    def process_reception_dept(self):
        temp = self.df[['접수일시', '담당부서_1차분류', '담당부서_2차분류', '담당부서_3차분류', '담당부서_4차분류']]
        dept_col = pd.Series(index = temp.index, name="접수부서")
        for i, row in temp.iterrows():
            last_dept = ""
            for j, val in row.items():
                dept = val
                if pd.isna(dept):
                    dept_col[i] = last_dept
                    last_dept = ""
                    break
                if j == "담당부서_4차분류":
                    dept_col[i] = dept
                    last_dept = ""
                    break
                last_dept = dept
        self.df = pd.concat([self.df, dept_col], axis=1)

    def process_grping_dept2(self):
        region_dept = ['경기북부사무소','경북북부사무소','전남동부사무소','강원영동사무소','소상공인과','성장지원과','지역정책과','지역혁신과','창업벤처과','경기지방중소벤처기업청','서울지방중소벤처기업청','충북지방중소벤처기업청','울산지방중소벤처기업청','부산지방중소벤처기업청','대구·경북지방중소벤처기업청','경남지방중소벤처기업청','전북지방중소벤처기업청','충남지방중소벤처기업청','광주·전남지방중소벤처기업청','인천지방중소벤처기업청','강원지방중소벤처기업청','대전·세종지방중소벤처기업청', '전북기계공업고등학교', '구미전자공업고등학교', '부산기계공업고등학교']
        etc1 = ['기획혁신담당관','재정행정담당관','기획재정담당관','혁신행정담당관','규제개혁법무담당관','정보화담당관','비상재난담당관','기획조정실','홍보담당관','디지털소통팀']
        etc2 = ['감사담당관','옴부즈만지원단','운영지원과']

        region_dept_map = {a:'지방청_국립공고' for a in region_dept}
        etc1_map = {a:'기조실_대변인' for a in etc1}
        etc2_map = {a:'운영지원과_감사실' for a in etc2}

        grp2_map = {}
        grp2_map = grp2_map | region_dept_map
        grp2_map = grp2_map | etc1_map
        grp2_map = grp2_map | etc2_map

        self.df['합계부서'] = self.df['접수부서'].map(grp2_map).fillna(self.df['담당부서_2차분류'])
        
    def process_grping_dept(self):
        grp_dept = pd.Series(index = self.df.index, name="합계부서")
        region_dept = ['경기북부사무소','경북북부사무소','전남동부사무소','강원영동사무소','소상공인과','성장지원과','지역정책과','지역혁신과','조정협력과','창업벤처과','경기지방중소벤처기업청','서울지방중소벤처기업청','충북지방중소벤처기업청','울산지방중소벤처기업청','부산지방중소벤처기업청','대구·경북지방중소벤처기업청','경남지방중소벤처기업청','전북지방중소벤처기업청','충남지방중소벤처기업청','광주·전남지방중소벤처기업청','인천지방중소벤처기업청','강원지방중소벤처기업청','대전·세종지방중소벤처기업청', '전북기계공업고등학교', '구미전자공업고등학교', '부산기계공업고등학교']
        etc1 = ['기획혁신담당관','재정행정담당관','혁신행정담당관','규제개혁법무담당관','정보화담당관','비상재난담당관','기획조정실','홍보담당관','디지털소통팀']
        etc2 = ['감사담당관','옴부즈만지원단','운영지원과']

        for i, row in self.df.iterrows():
            for j, val in row.items():
                if j == "담당부서_2차분류":
                    dept = val
                if j == "접수부서":
                    val = val.strip()
                    if val in region_dept:
                        grp_dept[i] = '지방청_국립공고'
                    elif val in etc1:
                        grp_dept[i] = '기조실_대변인'
                    elif val in etc2:
                        grp_dept[i] = '운영지원과_감사실'
                    else:
                        grp_dept[i] = dept
            
        self.df = pd.concat([self.df, grp_dept], axis = 1)

    def process_grping2(self):
        region_branch = ['경기지방중소벤처기업청','서울지방중소벤처기업청','충북지방중소벤처기업청','울산지방중소벤처기업청','부산지방중소벤처기업청','대구·경북지방중소벤처기업청','경남지방중소벤처기업청','전북지방중소벤처기업청','충남지방중소벤처기업청','광주·전남지방중소벤처기업청','인천지방중소벤처기업청','강원지방중소벤처기업청','대전·세종지방중소벤처기업청']
        branch_abb = {"경기지방중소벤처기업청":"경기청","서울지방중소벤처기업청":"서울청","충북지방중소벤처기업청":"충북청","울산지방중소벤처기업청":"울산청","부산지방중소벤처기업청":"부산청","대구·경북지방중소벤처기업청":"대구경북청","경남지방중소벤처기업청":"경남청","전북지방중소벤처기업청":"전북청","충남지방중소벤처기업청":"충남청","광주·전남지방중소벤처기업청":"광주전남청","인천지방중소벤처기업청":"인천청","강원지방중소벤처기업청":"강원청","대전·세종지방중소벤처기업청":"대전세종청"}
        school = ['전북기계공업고등학교','구미전자공업고등학교','부산기계공업고등학교']

        grp1_map = {a:'지방청' for a in region_branch}
        grp1_map['기획조종실'] = '기조실'
        school = {a:'학교' for a in school}
        grp1_map = grp1_map | school
        
        self.df['grp1'] = self.df['담당부서_2차분류'].map(grp1_map).fillna(self.df['담당부서_2차분류'])
        mapped = self.df['담당부서_2차분류'].map(branch_abb)
        self.df['grp2'] = mapped.fillna(self.df['접수부서'])
        
    def process_grping(self):
        region_branch = ['경기지방중소벤처기업청','서울지방중소벤처기업청','충북지방중소벤처기업청','울산지방중소벤처기업청','부산지방중소벤처기업청','대구·경북지방중소벤처기업청','경남지방중소벤처기업청','전북지방중소벤처기업청','충남지방중소벤처기업청','광주·전남지방중소벤처기업청','인천지방중소벤처기업청','강원지방중소벤처기업청','대전·세종지방중소벤처기업청']
        branch_abb = {"경기지방중소벤처기업청":"경기청","서울지방중소벤처기업청":"서울청","충북지방중소벤처기업청":"충북청","울산지방중소벤처기업청":"울산청","부산지방중소벤처기업청":"부산청","대구·경북지방중소벤처기업청":"대구경북청","경남지방중소벤처기업청":"경남청","전북지방중소벤처기업청":"전북청","충남지방중소벤처기업청":"충남청","광주·전남지방중소벤처기업청":"광주전남청","인천지방중소벤처기업청":"인천청","강원지방중소벤처기업청":"강원청","대전·세종지방중소벤처기업청":"대전세종청"}
        school = ['전북기계공업고등학교','구미전자공업고등학교','부산기계공업고등학교']

        grp1 = pd.Series(index = self.df.index, name="grp1")
        for i, row in self.df.iterrows():
            for j, val in row.items():
                if j == "담당부서_2차분류":
                    if val in region_branch:
                        grp1[i] = '지방청'
                    elif val == "기획조종실":
                        grp1[i] = '기조실'
                    elif val in school:
                        grp1[i] = '학교'
                    else:
                        grp1[i] = val
        self.df = pd.concat([self.df, grp1], axis = 1)

        grp2 = pd.Series(index = self.df.index, name="grp2")
        for i, row in self.df.iterrows():
            dept = ""
            for j, val in row.items():
                if j == "담당부서_2차분류" and val in region_branch:
                    if val in branch_abb.keys():
                        dept = branch_abb[val]
                if j == "접수부서":
                    if dept == "":
                        dept = val
            grp2[i] = dept
            dept = ""
        self.df = pd.concat([self.df, grp2], axis = 1)

    def evaluate(self, val):
        v = 0
        if val == "매우만족": v = 100
        if val == "만족": v = 75
        if val == "보통": v = 50
        if val == "불만": v = 25
        if val == "매우불만": v = 0
        if val == "평가없음": v = 0
        
        return v

    def process_satisfaction(self):
        satis_point = pd.Series(index = self.df.index, name="만족도점수")
        for i, row in self.df.iterrows():
            for j, val in row.items():
                if j == "최종만족도":
                    r = self.evaluate(val)
                    satis_point[i] = r

        self.df = pd.concat([self.df, satis_point], axis = 1)

    def process_satisfaction2(self):
        # satis_map = {"매우만족":100, "만족":75, "보통":50, "불만":25, "매우불만":0, "평가없음":0}
        satis_map = {"매우만족":100, "만족":85, "보통":70, "불만":55, "매우불만":40, "평가없음":0}
        
        self.df["만족도점수"] = self.df["최종만족도"].map(satis_map)
    
    def getDataFrame(self):
        return self.df
        
class MinwonDataFrame(pd.DataFrame):
    def __init__(self, *args, date_column=None, start_date=None, end_date=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_date = start_date
        self.end_date = end_date
        self.startDT = pd.to_datetime(self.start_date)
        self.endDT = pd.to_datetime(self.end_date)

        # self.minwon_data = self
        # df = self.minwon_data[self.minwon_data[field].between(left = self.startDT, right = self.endDT, inclusive='left')]
        # self = self.minwon_data[self.minwon_data[field].between(left = self.startDT, right = self.endDT, inclusive='left')]
        # df.to_excel('df.xlsx', index = True)
        
        # mask = (self[date_column] >= start_date) & (self[date_column] <= end_date)
        # self = self.loc[mask]

        if date_column:
            # if not pd.api.types.is_datetime64_any_dtype(self[date_column]):
            #     self[date_column] = pd.to_datetime(self[date_column])

            # 날짜 필터링 적용 (start_date, end_date가 주어졌을 때만)
            if start_date and end_date:
                mask = (self[date_column] >= self.start_date) & (self[date_column] < self.end_date)
                # 필터링된 데이터프레임으로 재정의
                # self.__init__(self.loc[mask], source=source, date_column=date_column)
                filtered_df = self.loc[mask]
                # print(filtered_df.count())
                self._update_inplace(filtered_df)

    def create_monthly_ranges(year):
        # 각 달의 시작일과 종료일을 저장할 리스트
        date_ranges = []
    
        # 1월부터 12월까지 반복
        for month in range(1, 13):
            # 해당 연도와 월의 마지막 날을 구함 (monthrange의 두 번째 반환 값이 마지막 날)
            last_day = calendar.monthrange(year, month)[1]
        
            # 월의 시작일과 종료일
            start_date = pd.Timestamp(year=year, month=month, day=1)
            end_date = pd.Timestamp(year=year, month=month, day=last_day)
        
            # 범위를 저장
            date_ranges.append((start_date, end_date))
        
            # DataFrame으로 변환
        df_ranges = pd.DataFrame(date_ranges, columns=['시작일', '종료일'])
    
        return df_ranges

    def create_weekly_ranges(year, month):
        # 해당 연도와 월의 마지막 날 구하기
        last_day = calendar.monthrange(year, month)[1]
    
        # 월의 시작일과 종료일
        start_date = pd.Timestamp(year=year, month=month, day=1)
        end_date = pd.Timestamp(year=year, month=month, day=last_day)
    
        # 주 단위로 나누기 (주간은 월요일 시작)
        date_range = pd.date_range(start=start_date, end=end_date, freq='W-MON')
    
        # 각 주의 시작일과 종료일 구하기
        weekly_ranges = []
        for i, start in enumerate(date_range):
            if i == len(date_range) - 1:
                # 마지막 주는 해당 월의 마지막 날로 종료일을 설정
                end = end_date
            else:
                end = date_range[i + 1] - pd.Timedelta(days=1)  # 종료일은 다음 주의 시작일 전날
            
            weekly_ranges.append((start, end))
        
        # DataFrame으로 변환
        df_weeks = pd.DataFrame(weekly_ranges, columns=['시작일', '종료일'])
        df_weeks['주차'] = [f'{i+1}주차' for i in range(len(weekly_ranges))]
    
        return df_weeks

def custom_mean(series):
    return series[series != 0].mean()

def custom_count(series):
    return series[series != 0].count()

import pandas as pd

def to_categorical_with_etc(series, allowed_categories, etc_label="기타", ordered=False):
    """
    지정된 값만 카테고리로 유지하고, 나머지는 기타로 변환한 후 Categorical로 변환합니다.

    Parameters:
        series (pd.Series): 변환 대상 시리즈
        allowed_categories (list): 허용된 카테고리 값 목록
        etc_label (str): 기타로 대체할 레이블 (기본값: '기타')
        ordered (bool): 순서 있는 범주형으로 만들지 여부 (기본값: False)

    Returns:
        pd.Categorical: 처리된 범주형 데이터
    """
    # 기타 처리
    replaced = series.where(series.isin(allowed_categories), etc_label)
    
    # 카테고리 리스트 (기타 포함)
    full_categories = allowed_categories + [etc_label] if etc_label not in allowed_categories else allowed_categories

    # Categorical 변환
    return pd.Categorical(replaced, categories=full_categories, ordered=ordered)

    
if __name__=='__main__':
    # file = "./minwon_raw_data.xlsx"
    file = "./minwon_processed.xlsx"
    start_date = '2025-01-01'
    end_date = '2026-01-01'

    minwon_processed1 = pd.read_excel("minwon_processed.xlsx", sheet_name = 0)
    # minwon_processed1 = minwon_processed[minwon_processed['repetition_type'] != '자민원']
    minwon_processed1 = minwon_processed1[minwon_processed1['민원유형'] != '취하민원']
    minwon_processed1 = minwon_processed1[minwon_processed1['민원유형'] != '협조민원']
    minwon_processed1 = minwon_processed1[minwon_processed1['처리유형_2단계'] != '2회 이상 보완요구 거부']
    minwon_processed1 = minwon_processed1[minwon_processed1['처리유형_2단계'] != '3회 반복종결']
    minwon_processed1 = minwon_processed1[minwon_processed1['처리유형_2단계'] != '특정한 요구행위 없이 제출']
    # minwon_processed1 = minwon_processed1[minwon_processed1['민원신청경로_2단계'] != '소극행정신고']
    
    summary = MinwonSummary(minwon_processed1, start_date=start_date, end_date=end_date)
    
    df_minus_repetition = summary.month_receipt()
    
    custom_order = ["중소기업정책실","창업벤처혁신실","소상공인정책실","상생협력정책국","기조실_대변인","운영지원과_감사실","지방청_국립공고"]

    df_minus_repetition = df_minus_repetition.reset_index()
    # df_minus_repetition['합계부서'] = to_categorical_with_etc(df_minus_repetition['합계부서'], custom_order, '기타')
    df_minus_repetition['합계부서'] = pd.Categorical(df_minus_repetition['합계부서'], custom_order)
    df_minus_repetition = df_minus_repetition.sort_values('합계부서')
    df_minus_repetition = df_minus_repetition.set_index(['담당부서_1차분류','합계부서'])

    satis_df = summary.satisfaction()

    # minwon_processed2 = minwon_processed[minwon_processed['repetition_type'] != '자민원']    
    processed_within = MinwonDataFrame(minwon_processed1, date_column="처리일자", start_date=start_date, end_date=end_date)
    # processed_2024 = MinwonDataFrame(minwon_processed, date_column="처리일자", start_date="2024-01-01", end_date="2025-01-01")
    # processed_2024 = processed_2024.set_index(['접수번호'])
    unsatisfied1 = processed_within[processed_within['최종만족도'] == '매우불만']
    unsatisfied2 = processed_within[processed_within['최종만족도'] == '불만']
    unsatisfied = pd.concat([unsatisfied1, unsatisfied2])
    unsatisfied2 = unsatisfied.copy()
    unsatisfied2 = unsatisfied2.reset_index()
    custom_order2 = ["중소기업정책실","창업벤처혁신실","소상공인정책실","기획조정실","지방청"]
    unsatisfied2['grp1'] = pd.Categorical(unsatisfied2['grp1'], custom_order2)
    unsatisfied2 = unsatisfied2.sort_values(['grp1', 'grp2'])
    # unsatisfied2 = unsatisfied2[['grp1','grp2','접수번호','신청정보_이름','신청정보_주소','신청정보_전화번호','신청정보_전자우편','민원제목','민원요지','담당자','최종만족도','최종만족도불만유형']]
    unsatisfied2 = unsatisfied2[['grp1','grp2','접수번호','신청정보_이름','민원제목','민원요지','담당자','최종만족도','최종만족도불만유형']]    
    
    unsatisfied2 = unsatisfied2.set_index(['grp1', 'grp2'])

    satisfied = processed_within[processed_within['최종만족도'] == '매우만족']
    satisfied.reset_index()
    custom_order2 = ["중소기업정책실","창업벤처혁신실","소상공인정책실","기획조정실","지방청"]
    satisfied['grp1'] = pd.Categorical(satisfied['grp1'], custom_order2)
    satisfied = satisfied.sort_values(['grp1', 'grp2'])
    # satisfied = satisfied[['grp1','grp2','접수번호','신청정보_이름','신청정보_주소','신청정보_전화번호','신청정보_전자우편','민원제목','민원요지','담당자','최종만족도','최종만족도불만유형']]
    satisfied = satisfied[['grp1','grp2','접수번호','신청정보_이름','민원제목','민원요지','담당자','최종만족도']]    
    satisfied = satisfied.set_index(['grp1', 'grp2'])    

    unsatisfied_table = unsatisfied.pivot_table(
        index = ["grp1", "grp2"],
        columns = "민원요지",
        values = "접수번호",
        aggfunc = "count",
    )
    unsatisfied_table = unsatisfied_table.stack()
    unsatisfied_table = unsatisfied_table.reset_index()
    unsatisfied_table['grp1'] = pd.Categorical(unsatisfied_table['grp1'], custom_order)
    unsatisfied_table = unsatisfied_table.sort_values(['grp1', 'grp2'])
    unsatisfied_table = unsatisfied_table.set_index(['grp1', 'grp2'])

    minwon_satis = summary.process_detail_and_satis(processed_within)

    process_cnt = processed_within.pivot_table(
        index="grp2",
        columns=["repetition_type","repetition_parent_id"],
        values="접수번호",
        fill_value="-",
        aggfunc="count"
    )
    custom_order = ["중소기업정책실","창업벤처혁신실","소상공인정책실","기획조정실","대변인","감사관","운영지원과","지방청","학교"]

    process_cnt = process_cnt.reset_index()
    # process_rank['grp1'] = pd.Categorical(process_rank['grp1'], custom_order)
    # process_rank = process_rank.sort_values(['grp1','grp2'])
    # process_rank = process_rank.sort_values(['접수번호'], ascending=False)
    process_cnt = process_cnt.set_index('grp2')

    processed_within['repetition_type'].fillna('-', inplace=True)

    rank2 = processed_within.pivot_table(
        index=["grp2"],
        columns=["민원유형","repetition_type"],
        values="접수번호",
        aggfunc="count",
        fill_value=0,
        margins=True,
        sort=True
    )
    # rank2[('rank','count1')] = rank2[('다부처.협조','-')] + rank2[('다부처민원','-')] + rank2[('일반민원','-')] + rank2[('협조민원','-')] + rank2[('다부처.병합','모민원')] + rank2[('다부처.빈발','대표민원')] + rank2[('병합민원','모민원')] + rank2[('빈발민원','대표민원')]

    # rank2[('rank','count2')] = rank2[('다부처.병합','모민원')] + rank2[('다부처.병합','자민원')] + rank2[('다부처.빈발','대표민원')] + rank2[('다부처.빈발','자민원')] + rank2[('다부처.협조','-')] + rank2[('다부처민원','-')] + rank2[('병합민원','모민원')] + rank2[('병합민원','자민원')] + rank2[('빈발민원','대표민원')] + rank2[('빈발민원','자민원')] + rank2[('일반민원','-')] + rank2[('취하민원','-')] + rank2[('협조민원','-')]

    rank2.reset_index(inplace=True)
    rank2.sort_values(['All'], ascending=False, inplace=True)
    rank2.set_index('grp2', inplace=True)

    satis_map = {"불만":"불만족", "매우불만":"불만족"}
    processed_within['불만족'] = processed_within['최종만족도'].map(satis_map)

    satis2 = processed_within.pivot_table(
        index=["grp1"],
        columns=["최종만족도불만유형"],
        values=["불만족"],
        aggfunc="count",
        fill_value=0,
        margins=True,
        margins_name="Total"
    )

    minimum = processed_within[['접수번호','접수일시','처리일자','처리완료예정일','신청정보_이름','민원유형','민원종류','분류유형','담당자','접수부서','합계부서','grp1','grp2']]
    
    if os.path.exists("minwon.xlsx"):
        os.remove("minwon.xlsx")

    summary.deferred = summary.deferred[['접수일시','처리일자','처리완료예정일','합계부서','접수부서','담당자']]
    summary.overdue = summary.overdue[['접수일시','처리일자','처리완료예정일','합계부서','접수부서','담당자']]
    summary.ontime = summary.ontime[['접수일시','처리일자','처리완료예정일','합계부서','접수부서','담당자','민원요지']]

    silguk_order = [
    '중소기업정책실',
    '창업벤처혁신실',
    '소상공인정책실',
    '상생협력정책국',
    '기조실_대변인',
    '운영지원과_감사실',
    '지방청_국립공고'
]

    silguk_cat = CategoricalDtype(
        categories=silguk_order,
        ordered=True
    )

    delay = pd.concat([summary.deferred, summary.overdue])
    delay['처리월'] = delay['처리일자'].dt.to_period('M')

    delay['합계부서'] = delay['합계부서'].astype(silguk_cat)

    delay['합계부서'] = delay['합계부서'].cat.add_categories(['기타']).fillna('기타')

    monthly_delay = (
        delay
        .groupby(['처리월', '합계부서', '접수부서'])
        .size()
        .reset_index(name='지연건수')
    )

    monthly_delay2 = pd.pivot_table(
        delay,
        index='처리월',
        columns=['합계부서', '접수부서'],
        values='접수일시',
        aggfunc='count',
        fill_value=0
    )

    monthly_delay3 = pd.pivot_table(
        delay,
        index='처리월',
        columns=['합계부서', '접수부서'],
        values='접수일시',
        aggfunc='count',
        fill_value=0,
        margins=True,
        margins_name='합계'
    )
    monthly_delay3 = monthly_delay3.sort_index(axis=1, level=[0, 1])

    final_df = (
        delay
        .groupby(['처리월', '합계부서', '접수부서'], observed=True)
        .agg(지연건수=('접수일시', 'count'))
        .reset_index()
        .sort_values(['처리월', '합계부서', '접수부서'])
    )
        
    with pd.ExcelWriter("minwon.xlsx") as writer:
        # df.to_excel(writer, sheet_name="접수")
        minimum.to_excel(writer, sheet_name="minimum")
        processed_within.to_excel(writer, sheet_name="202508")
        df_minus_repetition.to_excel(writer, sheet_name="접수_반복제거")
        summary.overdue.to_excel(writer, sheet_name="기한초과")
        summary.deferred.to_excel(writer, sheet_name="지연")
        monthly_delay.to_excel(writer, sheet_name="delay")
        monthly_delay2.to_excel(writer, sheet_name="delay2")
        monthly_delay3.to_excel(writer, sheet_name="delay3")
        final_df.to_excel(writer, sheet_name="final")
        summary.ontime.to_excel(writer, sheet_name="미처리_기한내")
        # satis_df.to_excel(writer, sheet_name="만족도")
        # unsatisfied2.to_excel(writer, sheet_name="불만족")
        # satisfied.to_excel(writer, sheet_name="매우만족")
        # unsatisfied_table.to_excel(writer, sheet_name="불만민원")
        # process_count.to_excel(writer, sheet_name="처리현황")
        # minwon_satis.to_excel(writer, sheet_name="처리상세")
        # minwon_satis_minus_repetition.to_excel(writer, sheet_name="처리상세_반복제거")
        # unsatisfied.to_excel(writer, sheet_name="만족도2")
        # process_rank.to_excel(writer, sheet_name="순위")
        # rank2.to_excel(writer, sheet_name="순위")
        # satis2.to_excel(writer, sheet_name="satisfaction")

