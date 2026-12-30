"""Profile the raw FOCUS sample and print the counts behind docs/data_issues.md.

Run from the repo root:  python scripts/profile_raw.py
"""
import duckdb

RAW = "data/raw/focus_sample_100000.csv.gz"
con = duckdb.connect()
# Read every column as text first, so values like the literal string 'NULL' are visible.
con.execute(f"create table r as select * from read_csv_auto('{RAW}', all_varchar=true)")


def num(col):
    return f"try_cast(nullif({col}, 'NULL') as double)"


def show(title, sql):
    print(f"\n{title}")
    for row in con.execute(sql).fetchall():
        print("  ", row)


cols = [c[0] for c in con.execute("describe r").fetchall()]
print(f"Rows: {con.execute('select count(*) from r').fetchall()[0][0]:,}   Columns: {len(cols)}")

print("\n1. Columns containing the text 'NULL'")
for c in cols:
    k = con.execute(f"select count(*) from r where {c} = 'NULL'").fetchall()[0][0]
    if k:
        print(f"   {c:<28}{k:>8,}")

show("2. Inconsistent casing", """
  select 'ChargeCategory', ChargeCategory, count(*) from r group by all
  union all select 'PricingCategory', PricingCategory, count(*) from r group by all
  union all select 'ChargeFrequency', ChargeFrequency, count(*) from r group by all
  order by 1, 3 desc""")

show("3. Credits vs usage by provider", f"""
  select ProviderName, ChargeCategory, count(*), round(sum({num('BilledCost')}), 2)
  from r group by all order by 1, 2""")

show("   Days with negative net billed cost", f"""
  select cast(ChargePeriodStart as date) d, round(sum({num('BilledCost')}), 2) c
  from r group by 1 having c < 0 order by 1""")

show("4. EffectiveCost > BilledCost", f"""
  select ProviderName, count(*) from r
  where {num('EffectiveCost')} > {num('BilledCost')} + 1e-9 group by 1""")

show("5. BilledCost > ListCost", f"""
  select ProviderName, count(*), round(sum({num('BilledCost')} - {num('ListCost')}), 2) from r
  where {num('ListCost')} < {num('BilledCost')} - 1e-9 group by 1""")

show("6. Charges outside their billing period", """
  select ProviderName, BillingPeriodStart, min(ChargePeriodStart), max(ChargePeriodStart), count(*)
  from r where ChargePeriodStart < BillingPeriodStart or ChargePeriodStart >= BillingPeriodEnd
  group by all""")

show("7. Charges by month", """
  select ProviderName, left(ChargePeriodStart, 7), count(*) from r group by all order by 2""")

show("8. Untagged rows by provider", """
  select ProviderName, count(*) filter (where Tags = 'NULL'), count(*) from r group by 1""")

show("9. Most common tag keys (note env/environment and ' org')", """
  select k, count(*) from (
    select unnest(json_keys(Tags)) k from r where Tags <> 'NULL'
  ) group by 1 order by 2 desc limit 12""")

show("10. Rows with zero billed and effective cost", f"""
  select count(*) from r where {num('BilledCost')} = 0 and {num('EffectiveCost')} = 0""")

show("11. Charge period length by provider", """
  select ProviderName,
         count(*) filter (where ChargePeriodEnd::timestamp - ChargePeriodStart::timestamp = interval 1 hour) hourly,
         count(*) filter (where ChargePeriodEnd::timestamp - ChargePeriodStart::timestamp = interval 1 day) daily
  from r group by 1""")

show("12. Usage rows without a ResourceId", """
  select ProviderName, count(*) from r
  where ResourceId = 'NULL' and lower(ChargeCategory) = 'usage' group by 1""")

show("13. AWS usage rows: billed cost present but effective cost zero, and rounded effective cost", f"""
  select count(*) filter (where {num('BilledCost')} <> 0) billed_nonzero,
         count(*) filter (where {num('BilledCost')} <> 0 and {num('EffectiveCost')} = 0) effective_zero,
         count(*) filter (where {num('EffectiveCost')} <> 0) effective_nonzero,
         count(*) filter (where {num('EffectiveCost')} <> 0
                          and {num('EffectiveCost')} = round({num('EffectiveCost')})) effective_whole_dollars
  from r where ProviderName = 'AWS' and ChargeCategory = 'Usage'""")

show("Totals", f"""
  select round(sum({num('BilledCost')}), 2) billed, round(sum({num('EffectiveCost')}), 2) effective,
         round(sum({num('ListCost')}), 2) list from r""")
