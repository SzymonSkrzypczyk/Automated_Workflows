# Lab 08

![Katowice transect](katowice.png)

My first two profiles were empty. The reference area was in component 13 and the transect didn't cross it, so I moved the reference area to component 10 (18.62–18.63°E, 50.06–50.07°N)

In [assessments 3 and 4](query1.csv) I increased the minimum coherence from 0.35 to 0.55 and the number of usable pixels dropped from 374,591 to 258,299. The attempt ID stayed the same as I only ran QC again. Both were below the required 15% coverage

At 4.82 km the point around −22 mm stayed in both profiles. Its coherence was 0.552, so it barely passed the second threshold. The point at 4.74 km had a coherence of 0.367 and dropped out. I wouldn't assume the whole area moved by 22 mm based on that one point

I ran the 20 December 2019 and 1 January 2020 pair in the same workspace. [Query 2](query2.csv) shows that the split and orbit correction for 20 December took 12.781 s the first time and 0.265 s to reuse in the second run. SNAP only had to do this step for 1 January, but it had to calculate the interferogram again as the pair changed
