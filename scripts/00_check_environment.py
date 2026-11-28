import sys,importlib.util,platform
print('OS:',platform.platform())
print('Python:',sys.version)
for module in ('pandas','openpyxl','eth_utils','pytest','ape','vyper','psycopg'):
    print(module+':', 'INSTALLED' if importlib.util.find_spec(module) else 'NOT INSTALLED')
