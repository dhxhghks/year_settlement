from minwon import MinwonSummary, round_up
import pandas as pd

df = pd.read_excel("minwon_processed.xlsx", sheet_name = 0)
s = MinwonSummary(df, '2024-05-01', '2025-05-01')
s.create_monthly_ranges()
s.create_month_df()
s.make_month_satis_total()

s2 = MinwonSummary(df, '2023-05-01', '2024-05-01')
s2.create_monthly_ranges()
s2.create_month_df()
s2.make_month_satis_total()

with pd.ExcelWriter("month_minwon.xlsx") as writer:
    s.months_minwon.to_excel(writer, sheet_name="24년5월~25년4월")
    s2.months_minwon.to_excel(writer, sheet_name="23년5월~24년4월")
    # # for idx, start_date, end_date, months, months_label in s.months_minwon.itertuples():
    # s.month_satis_depart_df.to_excel(writer, sheet_name='satis')
    # s.month_satis_depart_df.T.to_excel(writer, sheet_name='satis2')
    # for idx, start_date, end_date, months, months_label in s.months_minwon.itertuples():
    #     # df = s.month_satis_detail[idx]
    #     df = s.months_minwon[idx]
    #     # df = s.month_satis_depart_df[idx]
    #     df.to_excel(writer, sheet_name=months_label)
