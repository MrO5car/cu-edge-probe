import sys, ipaddress
import maxminddb
r=maxminddb.open_database(sys.argv[1])
out=[]
for net, iso in r:
    if iso=='CU': out.append(net)
a=list(ipaddress.collapse_addresses(out))
print('CU_NETS', len(a), 'ADDRS', sum(n.num_addresses for n in a))
for n in a: print('CUNET', n)
