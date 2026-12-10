# cells-only snapshot size estimate
# per cell: family 1B + len 1B + n 2B + f 4B + value bytes
# domain values "d000.example" = 13 chars; brand <=9; auth <=8; attachment <=6; band 2
sizes={
 "domain":36* (1+1+2+4+13),
 "brand":6*(1+1+2+4+9),
 "auth":4*(1+1+2+4+8),
 "attachment":4*(1+1+2+4+6),
 "band":4*(1+1+2+4+2),
}
cells=sum(sizes.values())
print("cells bytes:",cells, sizes)
# cache: 54 rows similar but no n/f duplication? same shape ~ cells
# Actually cache holds same 54 entries. Total:
print("index+cache ~", cells*2, "+headers ~30 =>", cells*2+30)
# with tighter value average
