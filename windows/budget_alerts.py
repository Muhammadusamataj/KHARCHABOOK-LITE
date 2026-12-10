"""Budget alerts (2.9.x): which budgets have reached 80% or gone past 100%.

Read only. It uses the budgets the owner already set (the Plot budget, the budget of each phase or category of a
Plot, and head budgets of any register) and the same spent figures those screens show. The computer's Overview and
the phone's Home show the same list.
"""

NEAR = 80   # percent: the owner asked for a warning at 80% and at 100%
OVER = 100


def _item(register, kind, name, budget, spent):
    if not budget or budget <= 0:
        return None
    percent = spent * 100 / budget
    if percent < NEAR:
        return None
    return {'ledger_id': register['id'], 'ledger': register['name'], 'kind': kind, 'name': name,
            'budget': int(budget), 'spent': int(spent), 'left': int(budget - spent),
            'percent': round(percent, 1), 'level': 'over' if percent >= OVER else 'near'}


def alerts(c):
    import sqlite3

    import project_file
    import store

    out = []
    for register in c.execute('SELECT id,name,type,is_sample FROM ledgers ORDER BY rowid'):
        register = dict(register)
        if register.get('is_sample'):
            continue
        if register['type'] == 'plot':
            plan = project_file.budget(c, register['id'], heads=False)
            out.append(_item(register, 'project', 'Plot budget', plan['target'], plan['actual']))
            for line in plan['items']:
                out.append(_item(register, 'phase', line['phase'], line['budget'], line['actual']))
        # Head budgets are rare; the head report files new entries under their accounts (a write), so it runs only
        # where a head budget is set, and a busy database never stops the Overview from opening.
        if not project_file.head_budgets(c, register['id']):
            continue
        try:
            heads = project_file.head_budget_report(c, register['id'])
        except (store.Invalid, sqlite3.OperationalError):
            continue
        for line in heads.get('items') or []:
            out.append(_item(register, 'head', line['name'], line['budget'], line['spent']))
    out = [a for a in out if a]
    out.sort(key=lambda a: (a['level'] != 'over', -a['percent'], a['ledger'].casefold(), a['name'].casefold()))
    return out
