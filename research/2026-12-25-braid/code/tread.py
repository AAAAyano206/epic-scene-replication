"""Retain pitch and shoulder grooves. Increase crown resolution within each of 84 blocks."""
def refined(text):
    changes=[('(.007,.00045),(.063,.00045)','*[(.007*(1+n),.00045) for n in range(9)]'),
             ('for q in range(5):','for q in range(12):'),
             ('f=base+l*6+q;faces.append((f,f+1,f+7,f+6))','f=base+l*13+q;faces.append((f,f+1,f+14,f+13))')]
    for old,new in changes:
        if text.count(old)!=1:raise ValueError(old)
        text=text.replace(old,new)
    return text
