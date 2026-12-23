"""Show all H3 retakes against their actual parents at identical timestamps."""
from panel import panel,O
for i in range(3):
    panel('review-'+str(i),[(O/(g+'-'+str(i)+'.mp4'),title) for g,title in [
        ('pulse','C  /  CONTACT IMPULSE'),('joint','D  /  C + GAUSSIAN MATERIAL'),
        ('reject','E  /  C + EXCLUSION'),('fused','F  /  E + COSMOS MATERIAL')]])
