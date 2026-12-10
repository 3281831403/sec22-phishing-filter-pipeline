# family cardinalities: domain 36 (6b), brand 6 (3b), auth 4 (2b), attachment 4 (2b), band 4 (2b)
bits=[6,3,2,2,2]
total=sum(bits)+1  # +label
print("bits/row incl label:",total,"-> bytes", (total+7)//8)
for rows in (600,1200,12000):
    sig=rows*3
    # cells: 54 cells, each header 4B + f 4B + value avg ~10B
    cell=54*(4+4+10)
    print("rows=%d sig=%d cells~%d total~%d (cap 1591/1715)"%(rows,sig,cell,sig+cell+40))
# distinct signature combos
print("36*6*4*4*4 =",36*6*4*4*4)
