from minwon import MinwonSummary, round_up
import pandas as pd

import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

df = pd.read_excel("minwon_processed.xlsx", sheet_name = 0)

s = MinwonSummary(df, '2024-01-01', '2025-01-01')
s.create_monthly_ranges()
s.create_month_df()
s.make_month_receipt()

s2 = MinwonSummary(df, '2025-01-01', '2026-01-01')
s2.create_monthly_ranges()
s2.create_month_df()
s2.make_month_receipt()

font_path = "c:/windows/fonts/NanumGothic.ttf"
fp = fm.FontProperties(fname=font_path)
plt.rc('font', family=fp.get_name())

df1 = s.months_minwon[['months','처리']]
df2 = s2.months_minwon[['months','처리']]
print(df1)
print(df2)

plt.figure(figsize=(8, 5))

first_period = pd.date_range(start='2024-01-01', periods=12, freq='MS')
second_period = pd.date_range(start='2025-01-01', periods=12, freq='MS')

plt.plot(df1['months'], df1['처리'], marker='o', label='2024년1월~24년12월')
plt.plot(df2['months'], df2['처리'], marker='s', linestyle='--', linewidth=2, alpha=0.6, label='2025년1월~25년12월')

plt.title('2024년 vs 2025년 월별 민원 처리 비교')
plt.xlabel('월')
plt.ylabel('접수')
# plt.xticks(range(1, 13), [f'{m}월' for m in df1['months'])
plt.ylim(0, 1000)
plt.grid(True)
plt.legend()
plt.tight_layout()

plt.show()
plt.savefig('processed_.jpg',format='jpg',dpi=300)
