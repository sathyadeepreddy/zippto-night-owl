# Phase 1 walkthrough

**Why do 29,343 trips show up at night even though the raw file contains midnight refunds?**

The filter applies to the original placement after conversion to IST. Refunds are linked by ID before period reporting. If a 20:00 order is refunded at 02:00 it remains a daytime trip. There are 2,946 such daytime purchases with night postings.

**How do you know a filtered view does not charge a store twice?**

Freeze ₹2,300 divided by the full number of deliveries for that store and night. Select ten of 40 and the slice receives ₹575. The test splits every store-night by arm and hour and sums the pieces. Empty nights stay in the calendar.

**Why can the worst city change depending on the question?**

Hyderabad lost ₹52.14 per trip. Gurugram lost ₹50.65 but handled 178 more trips. It therefore lost about ₹1,484 more in total. Per-order loss answers Q7. Total loss tells finance where the largest rupee exposure sits.

**What did the independent calculation catch?**

A float comparison put two exact ties below zero. DuckDB decimals and integer paise fixed the count. The base contribution does not use refunded GMV. The optional floor only affects the refund-adjusted sensitivity.

**How do I defend Q12?**

Take all 21,098 free and 20,902 control users. Left join only night deliveries so non-buyers remain. Divide 15,754 and 13,589 by their respective populations and calculate lift using unrounded rates. Buyers alone are a selected subset. Phase 1 reports this difference descriptively.
