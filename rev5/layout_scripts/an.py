import re,collections
def parse(t):
    st=[[]]
    for m in re.finditer(r'"((?:\\.|[^"\\])*)"|\(|\)|[^\s()]+',t):
        s=m[0]
        if s=='(':st.append([])
        elif s==')':
            x=st.pop();st[-1].append(x)
        else:st[-1].append(m[1] if s[0]=='"' else s)
    return st[0][0]
def g(n,k):return [x for x in n if isinstance(x,list) and x and x[0]==k]
