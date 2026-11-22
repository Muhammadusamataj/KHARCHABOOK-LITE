import json, os, sys, time, tempfile, statistics
from pathlib import Path

# Repeatable disposable perf measurement for 2.7.4 speed targets.
# Usage: python windows/tests/perf_accounting.py
# Never touches live data; uses a fresh temp KHARCHABOOK_HOME.

def setup_home():
    root = Path(tempfile.mkdtemp(prefix='kb-perf-'))
    os.environ['KHARCHABOOK_HOME'] = str(root)
    os.environ.setdefault('KHARCHABOOK_PORT', '18779')
    return root

def seed(db, root, n=5000, regs=4):
    import store
    store.migrate(db, root / 'Safety', 'perf')
    lids = []
    cats = [('Material', 'Cement'), ('Labour', ''), ('Utilities', 'Electricity'), ('Miscellaneous', '')]
    with store.connect(db) as c:
        for i in range(regs):
            lid = store.add_ledger(c, {
                'name': f'Register {i+1}',
                'type': 'plot' if i % 2 == 0 else 'general',
                'address': '', 'opening': 1000 * (i + 1),
            })
            lids.append(lid)
        for i in range(n):
            lid = lids[i % regs]
            cat, sub = cats[i % len(cats)]
            store.add_expense(c, {
                'ledger_id': lid,
                'date': f'2026-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}',
                'voucher': f'V{i+1}',
                'description': f'Expense item {i}',
                'amount': 100 + (i % 500),
                'direction': 'expense',
                'category': cat, 'subcategory': sub,
                'qty': 1 + (i % 3), 'unit': 'bag' if i % 4 == 0 else '',
                'rate': None,
            })
        c.commit()
    return lids

def ms(fn):
    t = time.perf_counter()
    r = fn()
    return (time.perf_counter() - t) * 1000, r

def measure():
    root = setup_home()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import store, accounting, easyaccounting, trialbalance, profitloss, balancesheet, projectreport
    db = root / 'kharchabook.sqlite3'
    lids = seed(db, root)
    # warm caches/plans
    with store.connect(db) as c:
        accounting.ledger(c, {})

    def run_reports():
        out = {}
        with store.connect(db) as c:
            out['summary'], _ = ms(lambda: easyaccounting.report(c))
            out['account_ledger'], _ = ms(lambda: accounting.ledger(c, {}))
            out['trial_balance'], _ = ms(lambda: trialbalance.report(c))
            out['trial_balance_register'], _ = ms(lambda: trialbalance.report(c, include_register=True))
            out['profit_loss'], _ = ms(lambda: profitloss.report(c))
            out['balance_sheet'], _ = ms(lambda: balancesheet.report(c))
            out['project_report'], _ = ms(lambda: projectreport.report(c, lids[0]))
        return out

    # 3 runs, take median
    runs = [run_reports() for _ in range(3)]
    report_times = {k: round(statistics.median(r[k] for r in runs), 1) for k in runs[0]}

    # save timing: insert via store.add_expense (core save path, recovery off)
    save_times = []
    with store.connect(db) as c:
        lid = lids[0]
        for i in range(10):
            t = time.perf_counter()
            store.add_expense(c, {
                'ledger_id': lid, 'date': '2026-11-21', 'voucher': f'P{i}',
                'description': f'Perf save {i}', 'amount': 123, 'direction': 'expense',
                'category': 'Miscellaneous', 'subcategory': '', 'qty': 1, 'unit': '', 'rate': None,
            })
            c.commit()
            save_times.append((time.perf_counter() - t) * 1000)
    save_ms = round(statistics.median(save_times), 1)

    result = {
        'entries': 5000, 'registers': 4,
        'save_ms_median': save_ms,
        'screens_ms_median': report_times,
        'home': str(root),
    }
    print(json.dumps(result, indent=2))
    if os.environ.get('KB_KEEP_TEST_HOME') != '1':
        import shutil
        shutil.rmtree(root, ignore_errors=True)
    return result

if __name__ == '__main__':
    measure()
