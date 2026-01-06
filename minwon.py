import pandas as pd
import glob
import os
import numpy as np
import math

import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

class MinwonSummary():
    def __init__(self, dataframe, start_date = None, end_date = None):
        self.orig_dataframe = dataframe
        self.start_date = start_date
        self.end_date = end_date
        self.startDT = pd.to_datetime(self.start_date)
        self.endDT = pd.to_datetime(self.end_date)
        self.ontime = None
        self.overdue = None
        self.deferred = None
        self.months_minwon = None
        self.date_ranges = []
        self.month_df_list = []
        self.month_df_dict = {}
        self.month_satis = {}
        self.month_satis_df = None
        self.month_satis_detail = {}
        self.month_satis_depart_df = None
        self.satis_total_df = None
        self.month_num_receipt = []

    def round_up(self, series, decimals):
        factor = 10 ** decimals
        return np.ceil(series * factor) / factor
        
    def create_monthly_ranges(self):
        month_cnt = (self.endDT.year - self.startDT.year) * 12 + (self.endDT.month - self.startDT.month)
        start_date = self.startDT
        months = []
        months_label_list = []
        index = []
        for cnt in range(1, month_cnt+1):
            index.append(start_date.strftime('%Y-%m'))
            months.append(start_date.strftime('%m월'))
            months_label_list.append(start_date.strftime('%Y년 %m월'))

            end_date = start_date + pd.DateOffset(months=1)
            self.date_ranges.append((start_date, end_date))
            start_date = end_date

        self.months_minwon = pd.DataFrame(self.date_ranges, columns=['start_date', 'end_date'], index=index)
        self.months_minwon['months'] = pd.Series(months, index=self.months_minwon.index)
        self.months_minwon['months_label'] = pd.Series(months_label_list, index=self.months_minwon.index)

        return self.months_minwon

    def create_month_df(self):
        for idx, startDT, endDT, months, months_label in self.months_minwon.itertuples():
            start_date = startDT.strftime('%Y-%m-%d')
            end_date = endDT.strftime('%Y-%m-%d')
            self.month_df_dict[idx] = MinwonDataFrame(self.orig_dataframe, date_column="처리일자", start_date=start_date, end_date=end_date)
     
    def month_receipt(self, df=None, start_date='', end_date=''):
        if df is None:
            df = self.orig_dataframe.copy()
        df = df.set_index('접수번호')

        start_date_DT = None
        end_date_DT = None
        if start_date is not None:
            start_date_DT = pd.to_datetime(start_date)
            end_date_DT = pd.to_datetime(end_date)
        else:
            start_date_DT = pd.to_datetime(self.start_date)
            end_date_DT = pd.to_datetime(self.end_date)

        print(f'start_date : {start_date_DT}')
        print(f'end_date : {end_date_DT}')

        df_b = df[df['접수일시'] < end_date_DT]
        a = df_b[df_b['처리일자'].isna()]
        b = df_b[df_b['처리일자'] >= end_date_DT]
        not_processed_df = pd.concat([a, b]) # end_date까지 처리되지 않음
        # self.ontime = not_processed_df[end_date_DT < not_processed_df['처리완료예정일']]
        self.ontime = not_processed_df[not_processed_df['처리완료예정일'] > end_date_DT]
        _ontime = self.pivot(self.ontime)

        self.overdue = not_processed_df[not_processed_df['처리완료예정일'] < end_date_DT]
        # self.overdue = not_processed_df[end_date_DT >= not_processed_df['처리완료예정일']] # TODO: 처리기한 연장 처리, 처리완료예정일 갱신안됨.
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

    def make_satis_department(self):
        total_df = MinwonDataFrame(self.orig_dataframe, date_column="처리일자", start_date=self.start_date, end_date=self.end_date)
        # self.satis_total_df = self.satis_detail_df(total_df)
        return self.satis_detail_df(total_df)

    def make_month_satis_total(self):
        satis = []
        df = self.orig_dataframe.copy()
        for idx, startDT, endDT, months, months_label in self.months_minwon.itertuples():
            start_date = startDT.strftime('%Y-%m-%d')
            end_date = endDT.strftime('%Y-%m-%d')
            tmp = self.satis_detail_df(MinwonDataFrame(df, date_column="처리일자", start_date=start_date, end_date=end_date))
            total_pt = tmp['점수'].sum()
            total_cnt = tmp['count'].sum()
            satis.append(round_up(total_pt / total_cnt, 3))
            self.month_satis[idx] = tmp
        self.months_minwon['만족도'] = pd.Series(satis, index=self.months_minwon.index)

    def make_month_receipt(self):
        num_receipt = []
        processed = []
        delay = []
        df = self.orig_dataframe.copy()
        with pd.ExcelWriter("month_receipt.xlsx") as writer:

            for idx, startDT, endDT, months, months_label in self.months_minwon.itertuples():
                start_date = startDT.strftime('%Y-%m-%d')
                end_date = endDT.strftime('%Y-%m-%d')
                # df = self.month_df_dict[idx]
                receipt = self.month_receipt(df, start_date, end_date)
                print(receipt)
                receipt.to_excel(writer, sheet_name=months_label)
                num_receipt.append(receipt['합계'].count())
                processed.append(receipt['소계'].count())
                delay.append(receipt['지연처리'].count())
        self.months_minwon['접수'] = pd.Series(num_receipt, index=self.months_minwon.index)
        self.months_minwon['처리'] = pd.Series(processed, index=self.months_minwon.index)
        self.months_minwon['지연'] = pd.Series(delay, index=self.months_minwon.index)

    def make_month_satis_detail(self):
        self.month_satis_detail = {}
        for idx, start_date, end_date, months, months_label in self.months_minwon.itertuples():
            print(f'month_satis ->{idx}')
            df = self.month_df_dict[idx]
            satis_df = self.satis_detail_df(df)
            self.month_satis_detail[idx] = satis_df
            satis_df = satis_df[satis_df['grp2'].isin(['전통시장과','소상공인정책과','기업금융과','창업정책과','벤처정책과','판로정책과'])]
            satis_df = satis_df.set_index('grp2')
            satis_df = satis_df[['만족도']]
            print(satis_df)
            tmp = satis_df.T
            tmp.index = [idx]
            self.month_satis_depart_df = pd.concat([self.month_satis_depart_df, tmp])
        print(self.month_satis_depart_df)
        
    def make_month_satis(self):
        for idx, start_date, end_date, months, months_label in self.months_minwon.itertuples():
            print(f'month_satis ->{idx}')
            df = self.month_df_dict[idx]

            tmp = self.make_month_satis_df(df)
            tmp.reset_index(inplace=True)
            tmp = tmp[tmp['grp2'].isin(['전통시장과','소상공인정책과','기업금융과','창업정책과','벤처정책과','판로정책과'])]
            self.month_satis[idx] = tmp
            self.month_satis_df = pd.concat([self.month_satis_df, tmp])

    def calc_satis_point(self, df):
        df["점수"] = df["매우만족"] * 100 + df["만족"] * 85 + df["보통"] * 70 + df["불만"] * 55 + df["매우불만"] * 40
        df["대상건수"] = df["매우만족"] + df["만족"] + df["보통"] + df["불만"] + df["매우불만"] + df["평가없음"]
        df["소계"] = df["매우만족"] + df["만족"] + df["보통"] + df["불만"] + df["매우불만"]
        return df["점수"] / df["소계"]

    def satis_detail_df(self, df):
        satis_detail_ = df.pivot_table(
            # index = ["grp1", "grp2"],
            index = ["grp2"],
            columns = "최종만족도",
            values = "처리일자",
            aggfunc = "count",
            margins = True,
            margins_name = "Total"
        )

        # satis_detail_ = df.pivot_table(
        #     index = ["담당부서_1차분류", "합계부서"],
        #     columns = "최종만족도",
        #     values = "처리일자",
        #     aggfunc = "count",
        #     fill_value = 0,
        #     margins = True,
        #     margins_name = "Total"
        # )

        satis_detail = pd.DataFrame(index=satis_detail_.index, columns=['매우만족','만족','보통','불만','매우불만','평가없음'])
        for col in satis_detail_.columns:
            satis_detail[col] = satis_detail_[col]

        satis_detail = satis_detail[['매우만족','만족','보통','불만','매우불만','평가없음',]]
        satis_detail = satis_detail.reset_index()
        satis_detail.fillna(0, inplace=True)
        satis_detail["점수"] = satis_detail["매우만족"] * 100 + satis_detail["만족"] * 85 + satis_detail["보통"] * 70 + satis_detail["불만"] * 55 + satis_detail["매우불만"] * 40
        satis_detail["count"] = satis_detail["매우만족"] + satis_detail["만족"] + satis_detail["보통"] + satis_detail["불만"] + satis_detail["매우불만"]
        satis_detail["만족도"] = round_up(satis_detail["점수"] / satis_detail["count"], 3)

        return satis_detail

    def make_month_satis_df(self, df):
        satis_pivot = df.pivot_table(
            index = ["담당부서_1차분류", "합계부서"],
            columns = "최종만족도",
            values = "처리일자",
            aggfunc = "count",
            fill_value = 0,
            # margins = True,
            # margins_name = "Total"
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

        satis["만족도점수"] = satis["점수"] / satis["소계"]

        custom_order = ["중소기업정책실", "창업벤처혁신실", "소상공인정책실", "기조실_대변인", "운영지원과_감사실", "지방청_국립공고"]
        satis['합계부서'] = pd.Categorical(satis['합계부서'], custom_order)
        satis = satis.sort_values('합계부서')
        satis = satis.set_index(['담당부서_1차분류','합계부서'])

        satis = satis[["대상건수", "평가없음", "소계", "매우만족", "만족", "보통", "불만", "매우불만", "만족도점수"]]

        return satis

    def satisfaction(self, df=None):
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

        satis["만족도점수"] = satis["점수"] / satis["소계"]

        custom_order = ["중소기업정책실", "창업벤처혁신실", "소상공인정책실", "기조실_대변인", "운영지원과_감사실", "지방청_국립공고"]
        satis['합계부서'] = pd.Categorical(satis['합계부서'], custom_order)
        satis = satis.sort_values('합계부서')
        satis = satis.set_index(['담당부서_1차분류','합계부서'])

        satis = satis[["대상건수", "평가없음", "소계", "매우만족", "만족", "보통", "불만", "매우불만", "만족도점수"]]

        return satis

    def satis_detail(self, df, order):

        satis_detail_ = df.pivot_table(
            # index = ["grp1", "grp2"],            
            index = ["grp2"],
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
        # satis_detail['grp1'] = pd.Categorical(satis_detail['grp1'], order)
        # satis_detail = satis_detail.sort_values(['grp1','grp2'])
        # satis_detail = satis_detail.set_index(['grp1','grp2'])
        satis_detail = satis_detail.sort_values(['grp2'])
        satis_detail = satis_detail.set_index(['grp2'])

        satis_detail.fillna(0, inplace=True)
        # satis_detail["점수"] = satis_detail["매우만족"] * 100 + satis_detail["만족"] * 75 + satis_detail["보통"] * 50 + satis_detail["불만"] * 25
        satis_detail["점수"] = satis_detail["매우만족"] * 100 + satis_detail["만족"] * 85 + satis_detail["보통"] * 70 + satis_detail["불만"] * 55 + satis_detail["매우불만"] * 40
        satis_detail["count"] = satis_detail["매우만족"] + satis_detail["만족"] + satis_detail["보통"] + satis_detail["불만"] + satis_detail["매우불만"]
        satis_detail["만족도"] = round_up(satis_detail["점수"] / satis_detail["count"], 1)
        # satis_detail["만족도"] = round_up(satis_detail["만족도"], 1)

        return satis_detail

    def process_detail(self, df, order):

        process_detail_ = df.pivot_table(
            # index = ["grp1", "grp2"],
            index = ["grp2"],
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

        # process_detail['grp1'] = pd.Categorical(process_detail['grp1'], order)
        # process_detail = process_detail.sort_values(['grp1','grp2'])
        # process_detail = process_detail.set_index(['grp1','grp2'])
        process_detail = process_detail.set_index(['grp2'])
        
        return process_detail

    def process_detail_and_satis(self, df):
        custom_order = ["중소기업정책실","창업벤처혁신실","소상공인정책실","기획조정실","옴부즈만지원단","대변인","감사관","운영지원과","지방청","학교"]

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
        self.df = pd.read_excel(self.file, sheet_name = 0, header=[0])
        # self.df = self.df.set_index(keys=["접수번호"])
        self.df = self.df.rename(columns={"민원처리기한_설정된처리일":"설정된처리일", "민원처리기한_처리완료예정일":"처리완료예정일", "민원처리기한_처리잔여일":"처리잔여일"})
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
                #print(row.loc[j])
                #print(f"index {j} -> value >{val}<")
                dept = val
                if pd.isna(dept):
                    #print(last_division)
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
        etc1 = ['기획혁신담당관','재정행정담당관','혁신행정담당관','규제개혁법무담당관','정보화담당관','비상재난담당관','기획조정실','홍보담당관','디지털소통팀','대변인']
        etc2 = ['감사관','옴부즈만지원단','운영지원과']

        region_dept_map = {a:'지방청_국립공고' for a in region_dept}
        etc1_map = {a:'기조실_대변인' for a in etc1}
        etc2_map = {a:'운영지원과_감사실' for a in etc2}

        grp2_map = {}
        grp2_map = grp2_map | region_dept_map
        grp2_map = grp2_map | etc1_map
        grp2_map = grp2_map | etc2_map

        self.df['합계부서'] = self.df['담당부서_2차분류'].map(grp2_map).fillna(self.df['담당부서_2차분류'])
        
    def process_grping_dept(self):
        grp_dept = pd.Series(index = self.df.index, name="합계부서")
        region_dept = ['경기북부사무소','경북북부사무소','전남동부사무소','강원영동사무소','소상공인과','성장지원과','지역정책과','지역혁신과','창업벤처과','경기지방중소벤처기업청','서울지방중소벤처기업청','충북지방중소벤처기업청','울산지방중소벤처기업청','부산지방중소벤처기업청','대구·경북지방중소벤처기업청','경남지방중소벤처기업청','전북지방중소벤처기업청','충남지방중소벤처기업청','광주·전남지방중소벤처기업청','인천지방중소벤처기업청','강원지방중소벤처기업청','대전·세종지방중소벤처기업청', '전북기계공업고등학교', '구미전자공업고등학교', '부산기계공업고등학교']
        etc1 = ['기획혁신담당관','재정행정담당관','혁신행정담당관','규제개혁법무담당관','정보화담당관','비상재난담당관','기획조정실','홍보담당관','디지털소통팀']
        etc2 = ['감사담당관','옴부즈만지원단','운영지원과']

        for i, row in self.df.iterrows():
            for j, val in row.items():
                if j == "담당부서_2차분류":
                    dept = val
                if j == "접수부서":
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

        if date_column:
            # 날짜 필터링 적용 (start_date, end_date가 주어졌을 때만)
            if start_date and end_date:
                mask = (self[date_column] >= self.start_date) & (self[date_column] < self.end_date)
                # 필터링된 데이터프레임으로 재정의
                filtered_df = self.loc[mask]
                self._update_inplace(filtered_df)
    
def custom_mean(series):
    return series[series != 0].mean()

def custom_count(series):
    return series[series != 0].count()
    
if __name__=='__main__':
    file_raw = "./minwon_raw_data.xlsx"

    # start_date = '2024-05-01'
    # end_date = '2025-05-01'

    start_date = '2025-01-01'
    end_date = '2026-01-01'
    
    minwon_processed = pd.read_excel("minwon_processed.xlsx", sheet_name = 0)
    # minwon_processed = minwon_processed[minwon_processed['repetition_type'] != '자민원']
    # minwon_processed = minwon_processed[minwon_processed['민원유형'] != '취하민원']
    # minwon_processed = minwon_processed[minwon_processed['민원유형'] != '협조민원']
    # minwon_processed = minwon_processed[minwon_processed['처리유형_2단계'] != '2회 이상 보완요구 거부']
    # minwon_processed = minwon_processed[minwon_processed['처리유형_2단계'] != '3회 반복종결']
    # minwon_processed = minwon_processed[minwon_processed['처리유형_2단계'] != '특정한 요구행위 없이 제출']
    
    summary = MinwonSummary(minwon_processed, start_date=start_date, end_date=end_date)
    satis_df2 = summary.satisfaction()

    processed_within = MinwonDataFrame(minwon_processed, date_column="처리일자", start_date=start_date, end_date=end_date)
    # unsatisfied1 = processed_within[processed_within['최종만족도'] == '매우불만']
    # unsatisfied2 = processed_within[processed_within['최종만족도'] == '불만']
    # unsatisfied = pd.concat([unsatisfied1, unsatisfied2])
    unsatisfied = processed_within[processed_within['최종만족도'].isin(['매우불만','불만'])]
    unsatisfied2 = unsatisfied.copy()
    unsatisfied2 = unsatisfied2.reset_index()
    custom_order2 = ["중소기업정책실","창업벤처혁신실","소상공인정책실","기획조정실","지방청"]
    unsatisfied2['grp1'] = pd.Categorical(unsatisfied2['grp1'], custom_order2)
    unsatisfied2 = unsatisfied2.sort_values(['grp1', 'grp2'])
    unsatisfied2 = unsatisfied2[['grp1','grp2','접수번호','신청정보_이름','신청정보_주소','신청정보_전화번호','신청정보_전자우편','민원제목','민원요지','담당자','최종만족도','최종만족도불만유형']]
    unsatisfied2 = unsatisfied2.set_index(['grp1', 'grp2'])
    
    unsatisfied_table = unsatisfied.pivot_table(
        index = ["grp1", "grp2"],
        columns = "민원요지",
        values = "접수번호",
        aggfunc = "count",
    )
    unsatisfied_table = unsatisfied_table.stack()
    unsatisfied_table = unsatisfied_table.reset_index()
    custom_order = ["중소기업정책실", "창업벤처혁신실", "소상공인정책실", "기조실_대변인", "운영지원과_감사실", "지방청_국립공고"]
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

    satis3 = processed_within.pivot_table(
        index=["grp2"],
        columns=["최종만족도불만유형"],
        values="불만족",
        aggfunc="count",
        fill_value=0,
        margins=True,
        # margins_name="Total"
    )
    satis3.reset_index(inplace=True)
    satis3.sort_values(['All'], ascending=False, inplace=True)
    satis3.set_index('grp2', inplace=True)

    # category_satis = processed_within.pivot_table(
    #     index = ["최종만족도"],
    #     columns = ["grp2", "분야별"],
    #     values = "처리일자",
    #     aggfunc = "count",
    #     fill_value = 0,
    #     # margins = True,
    #     # margins_name = "Total"
    # )
    # category_satis.reset_index(inplace=True)
    # category_satis = category_satis[category_satis['최종만족도'].isin(['매우만족','만족','보통','불만','매우불만'])]
    # # print(category_satis)
    # category_satis.set_index('최종만족도', inplace=True)

    # unsatisfied = processed_within[processed_within['불만족'] == '불만족']

    satis_df = summary.satis_detail_df(processed_within)
    satis_df = satis_df[satis_df['grp2'].isin(['전통시장과','소상공인정책과','기업금융과','창업정책과','벤처정책과','판로정책과'])]
    satis_df = satis_df.set_index('grp2')
    satis_df = satis_df[['만족도']]
    print(satis_df)
    # depart_satis = satis_df.T
    # depart_satis.index = [idx]
    print('--------------------------------------')
    print(satis_df)
    # top7 = processed_within['불만족'].value_counts().head(7).index
    # processed_top7 = processed_within[processed_within['grp2'].isin(top7)]

    processed_within['불만족'] = processed_within['최종만족도'].isin(['불만','매우불만']).astype(int)
    # total_cnt = processed_within['불만족'].count()
    grouped = processed_within.groupby('grp2').agg(
        총건수=('최종만족도','count'),
        불만족수=('불만족', 'sum')
    )
    grouped['불만족비율'] = grouped['불만족수'] / grouped['총건수']
    top7 = grouped.sort_values('불만족수', ascending=False).head(7)
    top7 = top7.sort_values('불만족수', ascending=True)
    top7_depts = top7.index.tolist()

    processed_within['부서_7'] = processed_within['grp2'].apply(lambda x:x if x in top7_depts else '기타')

    # font_path = "/mnt/c/windows/fonts/NanumGothic.ttf"
    font_path = 'c:/windows/fonts/malgun.ttf'
    font_prop = fm.FontProperties(fname=font_path)
    plt.rc('font', family=font_prop.get_name())
    plt.rcParams['axes.unicode_minus'] = False

    plt.figure(figsize=(8, 5))
    # top7['불만족비율'].sort_values(ascending=True).plot.barh(top7.index, top7['불만족비율'], color='salmon', edgecolor='black')
    colors = plt.cm.tab10.colors
    pastel_colors = [
        '#c7d3ec',  # 연한 파랑
        '#f4c2c2',  # 연한 핑크
        '#b2d8b2',  # 연한 초록
        '#f9d6a5',  # 연한 주황
        '#e0bbd3',  # 연보라
        '#d3e0dc',  # 민트
        '#fceeb5'   # 연노랑
    ]
    color_list = pastel_colors[:len(top7)]
    bars = plt.barh(top7.index, top7['불만족비율'], height=0.4, color=color_list, edgecolor='black', linewidth=0.3)

    for bar, dept in zip(bars, top7.index):
        불만족수 = top7.loc[dept, '불만족수']
        총건수 = top7.loc[dept, '총건수']
        label = f'{불만족수} / {총건수}'
        x_pos = bar.get_width() * 0.99
        y_pos = bar.get_y() + bar.get_height() / 2
        plt.text(x_pos, y_pos, label, va='center', ha='right', fontsize=8)
    
    plt.title('불만족 상위 7개 부서')
    plt.xlabel('불만족 비율')
    plt.tight_layout()
    plt.grid(axis='x', linestyle='--', alpha=0.5)
    plt.savefig('불만족비율_TOP7.jpg', dpi=300)
    # plt.show()

    # grouped_with_etc = processed_within.groupby('부서_7').agg(
    #     총건수=('최종만족도', 'count'),
    #     불만족수=('불만족', 'sum')
    # )
    # grouped_with_etc['불만족비율'] = grouped_with_etc['불만족수'] / grouped_with_etc['총건수']

    # plt.figure(figsize=(8, 5))
    # grouped_with_etc['불만족비율'].sort_values(ascending=True).plot.barh(color='skyblue', edgecolor='black')
    # plt.title('불만족 비율 (Top7 + 기타)')
    # plt.xlabel('불만족 비율')
    # plt.tight_layout()
    # plt.grid(axis='x', linestyle='--', alpha=0.5)
    # plt.savefig('불만족비율_TOP7_기타포함.jpg', dpi=300)
    # # plt.show()

    # heatmap_df = pd.crosstab(processed_within['부서_7'], processed_within['최종만족도'])

    # plt.figure(figsize=(10, 6))
    # sns.heatmap(heatmap_df, annot=True, cmap='YlGnBu', fmt='d')
    # plt.title('부서별 만족도 등급 분포 (Top7 + 기타)')
    # plt.ylabel('부서')
    # plt.xlabel('만족도 등급')
    # plt.tight_layout()
    # plt.savefig('만족도_등급분포_히트맵.jpg', dpi=300)
    # plt.show()

    # department_satis_top7 = processed_top7.pivot_table(
    #     index = ["최종만족도"],
    #     columns = ["grp2", "분야별"],
    #     values = "처리일자",
    #     aggfunc = "count",
    #     fill_value = 0,
    #     # margins = True,
    #     # margins_name = "Total"
    # )
    # print(department_satis)

    # sums = department_satis.sum()
    # top7 = sums.sort_values(ascending=False).head(7).index
    # department_satis_top7 = department_satis[top7]
    # department_satis_top7.reset_index(inplace=True)
    # department_satis_top7 = department_satis_top7[department_satis_top7['최종만족도'].isin(['매우만족','만족','보통','불만','매우불만'])]
    # department_satis_top7.set_index('최종만족도', inplace=True)
    # # department_satis_top7 = department_satis_top7.rename(columns = {"grp2":"부서"})

    # plt.figure(figsize=(5,3))
    # colors = plt.cm.tab10.colors
    # color_list = colors[:len(top7)]
    # department_satis_top7.plot.bar(color=color_list, edgecolor='black')

    plt.title('불만족 상위 7개 부서')
    # plt.ylabel('')
    plt.xlabel('불만족 비율 (불만족민원 / 전체민원)')
    plt.tight_layout()
    plt.grid(axis='y', linestyle='--', alpha=0.5)

    plt.savefig('top7_barplot.jpg',dpi=300)
    
    if os.path.exists("minwon2.xlsx"):
        os.remove("minwon2.xlsx")
        
    with pd.ExcelWriter("minwon2.xlsx") as writer:
        # df.to_excel(writer, sheet_name="접수")
        processed_within.to_excel(writer, sheet_name="202504")
        satis_df2.to_excel(writer, sheet_name="만족도")
        satis_df.to_excel(writer, sheet_name="만족도2")
        unsatisfied2.to_excel(writer, sheet_name="불만족")
        unsatisfied_table.to_excel(writer, sheet_name="불만민원")
        # process_count.to_excel(writer, sheet_name="처리현황")
        minwon_satis.to_excel(writer, sheet_name="처리상세")
        rank2.to_excel(writer, sheet_name="순위")
        satis2.to_excel(writer, sheet_name="satisfaction")
        satis3.to_excel(writer, sheet_name="sati3")
        # category_satis.to_excel(writer, sheet_name="분야")
        # department_satis_top7.to_excel(writer, sheet_name="부서별")
        

