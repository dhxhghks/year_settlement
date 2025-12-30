from minwon import MinwonSummary, round_up
import pandas as pd

import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

df = pd.read_excel("minwon_processed.xlsx", sheet_name = 0)
df = df[df['repetition_type'] != '자민원']
df = df[df['민원유형'] != '취하민원']
df = df[df['민원유형'] != '협조민원']
df = df[df['처리유형_2단계'] != '2회 이상 보완요구 거부']
df = df[df['처리유형_2단계'] != '3회 반복종결']
df = df[df['처리유형_2단계'] != '특정한 요구행위 없이 제출']

s = MinwonSummary(df, '2024-05-01', '2025-05-01')
s.create_monthly_ranges()
s.create_month_df()
s.make_month_satis_total()

s2 = MinwonSummary(df, '2023-05-01', '2024-05-01')
s2.create_monthly_ranges()
s2.create_month_df()
s2.make_month_satis_total()

font_path = "c:/windows/fonts/NanumGothic.ttf"
fp = fm.FontProperties(fname=font_path)
plt.rc('font', family=fp.get_name())

df1 = s.months_minwon[['months','만족도']]
df2 = s2.months_minwon[['months','만족도']]
print(df1)
print(df2)
mean_1 = round_up(df1['만족도'].mean(),2)
mean_2 = round_up(df2['만족도'].mean(),2)

plt.figure(figsize=(8, 5))

first_period = pd.date_range(start='2023-05-01', periods=12, freq='MS')
second_period = pd.date_range(start='2024-05-01', periods=12, freq='MS')

plt.plot(df1['months'], df1['만족도'], marker='o', label='2024년5월~25년4월')
plt.plot(df2['months'], df2['만족도'], marker='s', linestyle='--', linewidth=2, alpha=0.6, label='2023년5월~24년4월')

plt.axhline(mean_1, color='blue', linestyle=':', linewidth=1.0, alpha=1.0, label=f'평균 {mean_1}')
plt.axhline(mean_2, color='orange', linestyle=':', linewidth=1.0, alpha=1.0, label=f'평균 {mean_2}')

plt.title('2023년 vs 2024년 월별 민원 만족도 비교')
plt.xlabel('월')
plt.ylabel('만족도 점수')
# plt.xticks(range(1, 13), [f'{m}월' for m in df1['months'])
plt.ylim(58, 90)
plt.grid(True)
plt.legend()
plt.tight_layout()

plt.show()
plt.savefig('satis_.jpg',format='jpg',dpi=300)


# with pd.ExcelWriter("month_minwon.xlsx") as writer:
#     s.months_minwon.to_excel(writer, sheet_name="24년5월~25년4월")
#     s2.months_minwon.to_excel(writer, sheet_name="23년5월~24년4월")
    # # for idx, start_date, end_date, months, months_label in s.months_minwon.itertuples():
    # s.month_satis_depart_df.to_excel(writer, sheet_name='satis')
    # s.month_satis_depart_df.T.to_excel(writer, sheet_name='satis2')
    # for idx, start_date, end_date, months, months_label in s.months_minwon.itertuples():
    #     # df = s.month_satis_detail[idx]
    #     df = s.months_minwon[idx]
    #     # df = s.month_satis_depart_df[idx]
    #     df.to_excel(writer, sheet_name=months_label)
