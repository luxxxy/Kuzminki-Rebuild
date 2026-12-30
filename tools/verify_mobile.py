"""Check each mobile chunk header, bounds and manifest integrity before export."""
import json, pathlib, struct, sys
root=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "game/world")
m=json.loads((root/"manifest.json").read_text())
seen=set(); tris=total=0
for c in m["chunks"]:
    key=(c["x"],c["z"])
    assert key not in seen; seen.add(key)
    data=(root/c["file"]).read_bytes()
    assert len(data)==c["bytes"]
    magic, groups=struct.unpack_from("<4sI",data)
    assert magic==b"KZ01" and groups>0
    offset=8; count=0
    for _ in range(groups):
        mid,n=struct.unpack_from("<II",data,offset); offset+=8
        assert mid<len(m["materials"]) and n>0 and n%3==0
        offset+=n*32; count+=n//3
    assert offset==len(data) and count==c["triangles"]
    tris+=count; total+=len(data)
assert len(list(root.glob("*.kchunk")))==len(seen)
assert (int(m["spawn"][0]//m["chunk_size"]),int(m["spawn"][2]//m["chunk_size"])) in seen
assert total<150_000_000
print("VALIDATED",len(seen),"chunks",tris,"triangles",total,"bytes")
