"""Which requests a signed-in phone browser may make (deny-by-default).
Owned by the backend; tests/test_phone_routes.py checks this table against every real route."""

PUBLIC_REMOTE={'/login','/health','/favicon.svg','/favicon.ico','/icon.png','/manifest.webmanifest','/api/login','/api/sync'}
LOCAL_ONLY_PREFIX=('/api/ai/','/api/backup','/api/backups','/api/restore','/api/settings','/api/lan','/api/branding/set','/api/pick-folder','/api/reveal','/api/update','/api/rollback','/api/export/save','/api/cloud-folders','/api/sample','/api/window','/api/prefs/set','/api/categories/manage','/api/local-state','/api/expense-templates','/api/recurring','/api/payables','/api/receivables','/api/credits','/api/cashbank','/api/bankrecon','/api/accounting','/api/purchase-group','/api/attachments/','/api/receipts/','/api/tidy','/api/funds','/api/project-estimate','/api/monthly-reminder','/api/import/','/api/inventory','/api/payroll')
# Phone access is deny-by-default: a signed-in phone browser may use ONLY the routes below.
# A new route stays computer-only until someone adds it here on purpose (tests/test_phone_routes.py
# lists every route and fails when this table names a route that does not exist).
# (exact paths, path prefixes) per method; HEAD follows GET. LOCAL_ONLY_PREFIX above still applies.
REMOTE_ROUTES={
 'GET':({'/','/index.html','/login','/health','/favicon.svg','/favicon.ico','/icon.png','/manifest.webmanifest',
         '/api/ask','/api/assist/typical','/api/branding','/api/branding/logo','/api/categories','/api/construction-photo',
         '/api/construction-progress-history','/api/construction-schedule','/api/construction-stock','/api/dashboard','/api/deleted',
         '/api/history','/api/info','/api/meta','/api/monthly-candidates','/api/needs-attention','/api/people/names','/api/plot-budget',
         '/api/plot-commitments','/api/prefs','/api/project-file','/api/project-picture','/api/summary','/ask/print','/entry/print',
         '/export.pdf','/export.receipts.zip','/export.xlsx'},
        ('/static/','/api/attachment/','/api/expense/','/api/ledger/')),
 'POST':({'/api/client-error','/api/construction-stock','/api/construction-stock/preview','/api/construction-stock/quote',
          '/api/construction-stock/receipts','/api/expenses','/api/expenses/batch','/api/expenses/delete-preview','/api/expenses/delete-selected',
          '/api/ledgers','/api/login','/api/logout','/api/project-file/from-receipt','/api/project-file/upload','/api/sync'},
         ('/api/attachment/','/api/expense/','/api/batch/','/api/history/')),
 'PUT':({'/api/construction-schedule','/api/plot-budget','/api/plot-commitments','/api/receipt-policy'},
        ('/api/expense/','/api/ledger/','/api/project-file/document/')),
 'DELETE':(set(),('/api/attachment/','/api/expense/','/api/project-file/document/')),   # never /api/ledger/: registers are deleted on the computer
}
def remote_allowed(method,path):
 exact,prefix=REMOTE_ROUTES.get('GET' if method=='HEAD' else method,((),()))
 return path in exact or path.startswith(prefix)
