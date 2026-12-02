exec(open(str(work.parent/'stepcmd.py')).read())
do_step('purpose: Working Capital', lambda: page.get_by_role('button', name='Working Capital').click(), 's2')
