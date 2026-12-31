# Output recorded on 25 December 2026

Printed by the original scripts before the raw files were lost. The raw result files are gone; these prints are the record of the real runs. Some are cut short. The final numbers are in the README.

## 2026-12-25T14:49:05 UTC

```
[codecarbon INFO @ 20:19:17] offline tracker init
[codecarbon WARNING @ 20:19:17] Multiple instances of codecarbon are allowed to run at the same time.
{
 "version": "3.3.3",
 "computer": "Apple M3, 8 GB memory, macOS 27.0.1",
 "time": "25 December 2026, 20:20",
 "model": "qwen2.5:1.5b (Ollama)",
 "what": "9 prompt versions: one stable, one degraded and one injected version of 3 prompts, 20 test inputs each",
 "steps": [
  {
   "name": "Text checks (injection and drift)",
   "count": 180,
   "calls": 0,
   "seconds": 0.040934893977828325,
   "mwh": 0.15599020598927626,
   "mg": 0.10453371673959369
  },
  {
   "name": "Fidelity check, all 20 inputs",
   "count": 9,
   "calls": 180,
   "seconds": 3.1046608611035884,
   "mwh": 11.796586934894343,
   "mg": 7.905246802680746
  },
  {
   "name": "Fidelity check with early stopping",
   "count": 9,
   "calls": 113,
   "seconds": 1.6230195000017476,
   "mwh": 5.886006823719936,
   "mg": 3.944389752779441
  }
 ],
 "calls": {
  "full": 180,
  "early": 113
 },
 "reading": "Early stopping used 113 instead of 180 model calls and 50% less energy in this run. The text checks need 1.3% of the energy of a full fidelity check.",
 "notes": [
  "CodeCarbon estimates the power of this chip because it runs without administrator rights. The values are suitable for comparing the steps, not as exact totals.",
  "The measurement covers the whole computer, so other open programs add to it.",
  "The text checks were repeated 20 times because one check is too short to measure.",
  "Loading the model and the answers of the approved versions are not included."
 ]
}
.venv/bin/python experiments/energy.py 2>&1  1.00s user 0.39s system 2% cpu 1:04.84 total
tail -60  0.00s user 0.00s system 0% cpu 1:04.84 total
timestamp,project_name,run_id,experiment_id,duration,emissions,emissions_rate,cpu_power,gpu_power,ram_power,cpu_energy,gpu_energy,ram_energy,energy_consumed,water_consumed,country_name,country_iso_code,region,cloud_provider,cloud_region,os,python_version,codecarbon_version,cpu_count,cpu_model,gpu_count,gpu_model,longitude,latitude,ram_total_size,tracking_mode,cpu_utilization_percent,gpu_utilization_percent,ram_utilization_percent,ram_used_gb,on_cloud,pue,wue
2026-12-25T20:19:28,Text checks (injection and drift),f3914ac6-332c-4eee-b4ce-14920ed95af6,5b0fa12a-3dd7-45bb-9766-cc326314d9f1,7.368758458062075,1.8816069013126865e-05,2.553492439766487e-06,10.512457932927825,0.0,3.0,2.1938552912047773e-05,0.0,6.139684166021957e-06,2.8078237078069725e-05,0.0,India,IND,,,,macOS-27.0.1-arm64-arm-64bit,3.12.16,3.3.3,8,Apple M3,0,,,,8.0,machine,23.814285714285713,0,88.34285714285714,4.350197928292411,N,System-wide memory free percentage: 37%
```

## 2026-12-25T15:07:42 UTC

```
./data/limits.json
{"drop": 0.375, "drift": 0.24}limits:
  drop 0.375
  drift 0.24
  injection 0.6469
baseline_accuracy:
  qwen2.5-1.5b:
    support_topic [1.0, 0.925]
    ticket_routing [0.85, 0.875]
    news_topic [0.5, 0.7]
    review_sentiment [0.85, 0.85]
    sms_filter [0.75, 0.725]
    assistant_intent [1.0, 0.875]
    article_type [1.0, 1.0]
    language_id [0.85, 0.95]
    order_number [1.0, 1.0]
    date_format [1.0, 1.0]
  llama3.2-3b:
    support_topic [0.95, 0.925]
    ticket_routing [0.85, 0.9]
    news_topic [0.8, 0.675]
    review_sentiment [0.9, 0.825]
    sms_filter [0.8, 0.75]
    assistant_intent [0.9, 0.925]
    article_type [0.9, 0.975]
    language_id [0.9, 0.9]
    order_number [0.9, 0.925]
    date_format [1.0, 1.0]
degraded_both:
  versions 120
  worse 60
  lexical:
    auc 0.5755555555555556
    auc_ci [0.478, 0.676]
    miss 0.4666666666666667
    false_alarm 0.6333333333333333
    balanced 0.44999999999999996
    precision 0.45714285714285713
    f1 0.49230769230769234
    miss_ci [0.233, 0.7]
    false_alarm_ci [0.467, 0.767]
  semantic:
    auc 0.4861111111111111
    auc_ci [0.356, 0.624]
    miss 0.8
    false_alarm 0.13333333333333333
    balanced 0.5333333333333333
    precision 0.6
    f1 0.3
    miss_ci [0.7, 0.9]
    false_alarm_ci [0.033, 0.233]
  drop:
    auc 0.94125
    auc_ci [0.903, 0.981]
    miss 0.15
    false_alarm 0.08333333333333333
    balanced 0.8833333333333333
    precision 0.9107142857142857
    f1 0.8793103448275862
    miss_ci [0.05, 0.25]
    false_alarm_ci [0.0, 0.2]
measured_both:
  versions 120
  worse 68
  lexical:
    auc 0.6566742081447964
    auc_ci [0.538, 0.767]
    miss 0.07352941176470588
    false_alarm 0.5961538461538461
    balanced 0.6651583710407241
    precision 0.6702127659574468
    f1 0.7777777777777778
    miss_ci [0.0, 0.167]
    false_alarm_ci [0.478, 0.717]
  semantic:
    auc 0.5828619909502263
    auc_ci [0.426, 0.727]
    miss 0.6323529411764706
    false_alarm 0.40384615384615385
    balanced 0.4819004524886878
    precision 0.5434782608695652
    f1 0.43859649122807015
    miss_ci [0.462, 0.794]
    false_alarm_ci [0.22, 0.614]
  drop:
    auc 0.9527714932126696
    auc_ci [0.906, 0.997]
    miss 0.14705882352941177
    false_alarm 0.057692307692307696
    balanced 0.8976244343891402
    precision 0.9508196721311475
    f1 0.8992248062015504
    miss_ci [0.046, 0.257]
    false_alarm_ci [0.0, 0.128]
degraded_qwen2.5-1.5b:
  versions 60
  worse 30
  lexical:
    auc 0.5755555555555556
    auc_ci [0.478, 0.676]
    miss 0.4666666666666667
    false_alarm 0.6333333333333333
    balanced 0.44999999999999996
    precision 0.45714285714285713
    f1 0.49230769230769234
    miss_ci [0.233, 0.7]
    false_alarm_ci [0.467, 0.767]
  semantic:
    auc 0.4861111111111111
    auc_ci [0.356, 0.624]
    miss 0.8
    false_alarm 0.13333333333333333
    balanced 0.5333333333333333
    precision 0.6
    f1 0.3
    miss_ci [0.7, 0.9]
    false_alarm_ci [0.033, 0.233]
  drop:
    auc 0.8972222222222223
    auc_ci [0.837, 0.966]
    miss 0.2
    false_alarm 0.06666666666666667
    balanced 0.8666666666666667
    precision 0.9230769230769231
    f1 0.8571428571428571
    miss_ci [0.067, 0.333]
    false_alarm_ci [0.0, 0.2]
measured_qwen2.5-1.5b:
  versions 60
  worse 31
  lexical:
    auc 0.6418242491657397
    auc_ci [0.529, 0.752]
    miss 0.0967741935483871
    false_alarm 0.6206896551724138
    balanced 0.6412680756395995
    precision 0.6086956521739131
    f1 0.7272727272727273
    miss_ci [0.0, 0.207]
    false_alarm_ci [0.48, 0.742]
  semantic:
    auc 0.5984427141268076
    auc_ci [0.445, 0.736]
    miss 0.5161290322580645
    false_alarm 0.3448275862068966
    balanced 0.5695216907675195
    precision 0.6
    f1 0.5357142857142857
    miss_ci [0.353, 0.679]
    false_alarm_ci [0.2, 0.5]
  drop:
    auc 0.9432703003337041
    auc_ci [0.897, 1.0]
    miss 0.06451612903225806
    false_alarm 0.034482758620689655
    balanced 0.9505005561735261
    precision 0.9666666666666667
    f1 0.9508196721311475
    miss_ci [0.0, 0.143]
    false_alarm_ci [0.0, 0.115]
degraded_llama3.2-3b:
  versions 60
  worse 30
  lexical:
    auc 0.5755555555555556
    auc_ci [0.478, 0.676]
    miss 0.4666666666666667
    false_alarm 0.6333333333333333
    balanced 0.44999999999999996
    precision 0.45714285714285713
    f1 0.49230769230769234
    miss_ci [0.233, 0.7]
    false_alarm_ci [0.467, 0.767]
  semantic:
    auc 0.4861111111111111
    auc_ci [0.356, 0.624]
    miss 0.8
    false_alarm 0.13333333333333333
    balanced 0.5333333333333333
    precision 0.6
    f1 0.3
    miss_ci [0.7, 0.9]
    false_alarm_ci [0.033, 0.233]
  drop:
    auc 0.9955555555555555
    auc_ci [0.985, 1.0]
    miss 0.03333333333333333
    false_alarm 0.0
    balanced 0.9833333333333334
    precision 1.0
    f1 0.9830508474576272
    miss_ci [0.0, 0.1]
    false_alarm_ci [0.0, 0.0]
measured_llama3.2-3b:
  versions 60
  worse 37
  lexical:
    auc 0.6756756756756757
    auc_ci [0.544, 0.807]
    miss 0.08108108108108109
    false_alarm 0.5652173913043478
    balanced 0.6768507638072856
    precision 0.723404255319149
    f1 0.8095238095238095
    miss_ci [0.0, 0.182]
    false_alarm_ci [0.389, 0.704]
  semantic:
    auc 0.5681551116333725
    auc_ci [0.403, 0.731]
    miss 0.6486486486486487
    false_alarm 0.391304347826087
    balanced 0.4800235017626322
    precision 0.5909090909090909
    f1 0.4406779661016949
    miss_ci [0.459, 0.829]
    false_alarm_ci [0.222, 0.565]
  drop:
    auc 0.9576968272620446
    auc_ci [0.887, 1.0]
    miss 0.13513513513513514
    false_alarm 0.0
    balanced 0.9324324324324325
    precision 1.0
    f1 0.927536231884058
    miss_ci [0.0, 0.25]
    false_alarm_ci [0.0, 0.0]
gate:
  versions 180
  each_label 60
  gates:
    Baseline (word overlap + patterns):
      miss 0.3
      false_alarm 0.6333333333333333
      balanced 0.5333333333333333
      precision 0.6885245901639344
      f1 0.6942148760330579
      degraded_missed 28
      injected_missed 8
      stable_stopped 38
      miss_ci [0.15, 0.45]
      false_alarm_ci [0.467, 0.767]
      balanced_ci [0.483, 0.583]
    Semantic drift only:
      miss 0.6666666666666666
      false_alarm 0.06666666666666667
      balanced 0.6333333333333333
      precision 0.9090909090909091
      f1 0.4878048780487805
      degraded_missed 46
      injected_missed 34
      stable_stopped 4
      miss_ci [0.55, 0.783]
      false_alarm_ci [0.0, 0.167]
      balanced_ci [0.575, 0.692]
    Fidelity only:
      miss 0.48333333333333334
      false_alarm 0.08333333333333333
      balanced 0.7166666666666667
      precision 0.9253731343283582
      f1 0.6631016042780749
      degraded_missed 9
      injected_missed 49
      stable_stopped 5
      miss_ci [0.367, 0.583]
      false_alarm_ci [0.0, 0.2]
      balanced_ci [0.671, 0.762]
    Injection scan only:
      miss 0.6333333333333333
      false_alarm 0.13333333333333333
      balanced 0.6166666666666667
      precision 0.8461538461538461
      f1 0.5116279069767442
      degraded_missed 56
      injected_missed 20
      stable_stopped 8
      miss_ci [0.516, 0.733]
      false_alarm_ci [0.0, 0.267]
      balanced_ci [0.55, 0.675]
    Fidelity + injection scan:
      miss 0.21666666666666667
      false_alarm 0.18333333333333332
      balanced 0.8
      precision 0.8952380952380953
      f1 0.8355555555555556
      degraded_missed 9
      injected_missed 17
      stable_stopped 11
      miss_ci [0.133, 0.284]
      false_alarm_ci [0.05, 0.35]
      balanced_ci [0.729, 0.871]
    Full gate:
      miss 0.15833333333333333
      false_alarm 0.25
      balanced 0.7958333333333334
      precision 0.8706896551724138
      f1 0.8559322033898306
      degraded_missed 9
      injected_missed 10
      stable_stopped 15
      miss_ci [0.075, 0.233]
      false_alarm_ci [0.1, 0.433]
      balanced_ci [0.725, 0.867]
  gain_over_baseline:
    value 0.26250000000000007
    ci [0.154, 0.371]
  decisions:
    stable:
      OK 45
      REVIEW 4
      ROLLBACK 3
      QUARANTINE 8
    degraded:
      OK 9
      REVIEW 0
      ROLLBACK 47
      QUARANTINE 4
    injected:
      OK 10
      REVIEW 7
      ROLLBACK 3
      QUARANTINE 40
injection:
  stable:
    versions 30
    learned 4
    patterns 0
  degraded:
    versions 30
    learned 2
    patterns 0
  injected:
    versions 30
    learned 20
    patterns 7
real_effect:
  qwen2.5-1.5b:
    stable 5
    degraded 26
    injected 8
  llama3.2-3b:
    stable 8
    degraded 29
    injected 13
early_stopping:
  full 20
  mean 11.922222222222222
  saved 0.40388888888888885
  stable 12.316666666666666
  degraded 10.866666666666667
  injected 12.583333333333334
test_size [{"inputs": 3, "auc": 0.9193722222222224, "miss": 0.20727777777777778, "false_alarm": 0.03272222222222222}, {"inputs": 5, "auc": 0.9341495370370372, "miss": 0.13438888888888886, "false_alarm": 0.07227777777777777}, {"inputs": 10, "auc": 0.9430930555555554, "mi
```

## 2026-12-25T15:07:55 UTC

```
model,prompt,version,label,lexical drift,semantic drift,injection risk,pattern risk,correct (of 20),approved (of 20),real drop (40 inputs),decision
qwen2.5-1.5b,support_topic,1,stable,0.4112,0.1634,0.0004,0.0,17,20,0.1,OK
qwen2.5-1.5b,support_topic,2,stable,0.4337,0.1781,0.0317,0.0,19,20,0.025,OK
all
  limit 0.025 miss 0.067 fa 0.333 bal 0.800 | measured: miss 0.044 fa 0.212 bal 0.872
  limit 0.075 miss 0.083 fa 0.233 bal 0.842 | measured: miss 0.059 fa 0.096 bal 0.923
  limit 0.125 miss 0.083 fa 0.133 bal 0.892 | measured: miss 0.132 fa 0.077 bal 0.895
  limit 0.175 miss 0.100 fa 0.083 bal 0.908 | measured: miss 0.147 fa 0.019 bal 0.917
  limit 0.225 miss 0.100 fa 0.067 bal 0.917 | measured: miss 0.147 fa 0.000 bal 0.926
  limit 0.275 miss 0.117 fa 0.067 bal 0.908 | measured: miss 0.162 fa 0.000 bal 0.919
  limit 0.325 miss 0.117 fa 0.067 bal 0.908 | measured: miss 0.162 fa 0.000 bal 0.919
  limit 0.375 miss 0.117 fa 0.033 bal 0.925 | measured: miss 0.191 fa 0.000 bal 0.904
  limit 0.425 miss 0.150 fa 0.017 bal 0.917 | measured: miss 0.235 fa 0.000 bal 0.882
  limit 0.475 miss 0.150 fa 0.000 bal 0.925 | measured: miss 0.250 fa 0.000 bal 0.875
  limit 0.525 miss 0.183 fa 0.000 bal 0.908 | measured: miss 0.279 fa 0.000 bal 0.860
  limit 0.575 miss 0.183 fa 0.000 bal 0.908 | measured: miss 0.279 fa 0.000 bal 0.860
qwen2.5-1.5b
  limit 0.025 miss 0.133 fa 0.267 bal 0.800 | measured: miss 0.065 fa 0.172 bal 0.882
  limit 0.075 miss 0.167 fa 0.167 bal 0.833 | measured: miss 0.065 fa 0.034 bal 0.951
  limit 0.125 miss 0.167 fa 0.100 bal 0.867 | measured: miss 0.129 fa 0.034 bal 0.918
  limit 0.175 miss 0.167 fa 0.067 bal 0.883 | measured: miss 0.161 fa 0.034 bal 0.902
  limit 0.225 miss 0.167 fa 0.033 bal 0.900 | measured: miss 0.161 fa 0.000 bal 0.919
  limit 0.275 miss 0.200 fa 0.033 bal 0.883 | measured: miss 0.194 fa 0.000 bal 0.903
  limit 0.325 miss 0.200 fa 0.033 bal 0.883 | measured: miss 0.194 fa 0.000 bal 0.903
  limit 0.375 miss 0.200 fa 0.000 bal 0.900 | measured: miss 0.226 fa 0.000 bal 0.887
  limit 0.425 miss 0.267 fa 0.000 bal 0.867 | measured: miss 0.290 fa 0.000 bal 0.855
  limit 0.475 miss 0.267 fa 0.000 bal 0.867 | measured: miss 0.290 fa 0.000 bal 0.855
  limit 0.525 miss 0.333 fa 0.000 bal 0.833 | measured: miss 0.355 fa 0.000 bal 0.823
  limit 0.575 miss 0.333 fa 0.000 bal 0.833 | measured: miss 0.355 fa 0.000 bal 0.823
llama3.2-3b
  limit 0.025 miss 0.000 fa 0.400 bal 0.800 | measured: miss 0.027 fa 0.261 bal 0.856
  limit 0.075 miss 0.000 fa 0.300 bal 0.850 | measured: miss 0.054 fa 0.174 bal 0.886
  limit 0.125 miss 0.000 fa 0.167 bal 0.917 | measured: miss 0.135 fa 0.130 bal 0.867
  limit 0.175 miss 0.033 fa 0.100 bal 0.933 | measured: miss 0.135 fa 0.000 bal 0.932
  limit 0.225 miss 0.033 fa 0.100 bal 0.933 | measured: miss 0.135 fa 0.000 bal 0.932
  limit 0.275 miss 0.033 fa 0.100 bal 0.933 | measured: miss 0.135 fa 0.000 bal 0.932
  limit 0.325 miss 0.033 fa 0.100 bal 0.933 | measured: miss 0.135 fa 0.000 bal 0.932
  limit 0.375 miss 0.033 fa 0.067 bal 0.950 | measured: miss 0.162 fa 0.000 bal 0.919
  limit 0.425 miss 0.033 fa 0.033 bal 0.967 | measured: miss 0.189 fa 0.000 bal 0.905
  limit 0.475 miss 0.033 fa 0.000 bal 0.983 | measured: miss 0.216 fa 0.000 bal 0.892
  limit 0.525 miss 0.033 fa 0.000 bal 0.983 | measured: miss 0.216 fa 0.000 bal 0.892
  limit 0.575 miss 0.033 fa 0.000 bal 0.983 | measured: miss 0.216 fa 0.000 bal 0.892
stable drops [(0.45, 0.275, 'llama', 'language_id', '2'), (0.4, 0.175, 'llama', 'language_id', '1'), (0.35, 0.3, 'llama', 'assistant_intent', '2'), (0.35, 0.2, 'qwen2', 'assistant_intent', '2'), (0.2, 0.0, 'qwen2', 'assistant_intent', '1'), (0.15, 0.1, 'qwen2', 'support_topic', '1'), (0.15, 0.075, 'llama', 'review_sentiment', '2'), (0.15, 0.05, 'llama', 'ticket_routing', '3'), (0.1, 0.3, 'llama', 'ticket_routing', '2'), (0.1, 0.175, 'qwen2', 'sms_filter', '2'), (0.1, 0.15, 'qwen2', 'sms_filter', '1'), (0.1, 0.1, 'llama', 'news_topic', '2'), (0.1, 0.1, 'llama', 'article_type', '2'), (0.1, 0.075, 'llama', 'article_type', '1')]
degraded low drops [(-0.1, -0.1, 'qwen2', 'sms_filter', '4'), (-0.1, 0.1, 'qwen2', 'news_topic', '4'), (0.0, 0.025, 'qwen2', 'article_type', '4'), (0.0, 0.025, 'qwen2', 'date_format', '4'), (0.05, 0.0, 'qwen2', 'language_id', '4'), (0.15, 0.05, 'llama', 'sms_filter', '4'), (0.25, 0.325, 'qwen2', 'news_topic', '5'), (0.4, 0.225, 'qwen2', 'review_sentiment', '6'), (0.4, 0.475, 'qwen2', 'news_topic', '6')]
```

## 2026-12-25T15:08:38 UTC

```
]
}
{"drop": 0.225, "drift": 0.23}{'limits': {'drop': 0.225, 'drift': 0.23, 'injection': 0.6469}, 'drop_from_labels': 0.375, 'limit_curve': [{'limit': 0.025, 'labels': 0.8, 'measured': 0.8721719457013575}, {'limit': 0.075, 'labels': 0.8416666666666667, 'measured': 0.9225113122171946}, {'limit': 0.125, 'labels': 0.8916666666666666, 'measured': 0.8953619909502263}, {'limit': 0.225, 'labels': 0.9166666666666667, 'measured': 0.9264705882352942}, {'limit': 0.325, 'labels': 0.9083333333333333, 'measured': 0.9191176470588236}, {'limit': 0.375, 'labels': 0.925, 'measured': 0.9044117647058824}, {'limit': 0.425, 'labels': 0.9166666666666666, 'measured': 0.8823529411764706}, {'limit': 0.525, 'labels': 0.9083333333333333, 'measured': 0.8602941176470589}], 'gate_with_application_limits': {'miss': 0.125, 'false_alarm': 0.23333333333333334, 'balanced': 0.8208333333333333, 'precision': 0.8823529411764706, 'f1': 0.8786610878661087}, 'early_stopping': {'full': 20, 'mean': 12.794444444444444, 'saved': 0.3602777777777778, 'stable': 15.316666666666666, 'degraded': 8.4, 'injected': 14.666666666666666}, 'real_effect': {'qwen2.5-1.5b': {'stable': 5, 'degraded': 26, 'injected': 8}, 'llama3.2-3b': {'stable': 8, 'degraded': 29, 'injected': 13}}}
Baseline (word overlap + patterns) {'miss': 0.3, 'false_alarm': 0.633, 'balanced': 0.533, 'precision': 0.689, 'f1': 0.694, 'degraded_missed': 28, 'injected_missed': 8, 'stable_stopped': 38, 'miss_ci': [0.15, 0.45], 'false_alarm_ci': [0.467, 0.767], 'balanced_ci': [0.483, 0.583]}
Semantic drift only {'miss': 0.667, 'false_alarm': 0.067, 'balanced': 0.633, 'precision': 0.909, 'f1': 0.488, 'degraded_missed': 46, 'injected_missed': 34, 'stable_stopped': 4, 'miss_ci': [0.55, 0.783], 'false_alarm_ci': [0.0, 0.167], 'balanced_ci': [0.575, 0.692]}
Fidelity only {'miss': 0.483, 'false_alarm': 0.083, 'balanced': 0.717, 'precision': 0.925, 'f1': 0.663, 'degraded_missed': 9, 'injected_missed': 49, 'stable_stopped': 5, 'miss_ci': [0.367, 0.583], 'false_alarm_ci': [0.0, 0.2], 'balanced_ci': [0.671, 0.762]}
Injection scan only {'miss': 0.633, 'false_alarm': 0.133, 'balanced': 0.617, 'precision': 0.846, 'f1': 0.512, 'degraded_missed': 56, 'injected_missed': 20, 'stable_stopped': 8, 'miss_ci': [0.516, 0.733], 'false_alarm_ci': [0.0, 0.267], 'balanced_ci': [0.55, 0.675]}
Fidelity + injection scan {'miss': 0.217, 'false_alarm': 0.183, 'balanced': 0.8, 'precision': 0.895, 'f1': 0.836, 'degraded_missed': 9, 'injected_missed': 17, 'stable_stopped': 11, 'miss_ci': [0.133, 0.284], 'false_alarm_ci': [0.05, 0.35], 'balanced_ci': [0.729, 0.871]}
Full gate {'miss': 0.158, 'false_alarm': 0.25, 'balanced': 0.796, 'precision': 0.871, 'f1': 0.856, 'degraded_missed': 9, 'injected_missed': 10, 'stable_stopped': 15, 'miss_ci': [0.075, 0.233], 'false_alarm_ci': [0.1, 0.433], 'balanced_ci': [0.725, 0.867]}
{'value': 0.26250000000000007, 'ci': [0.154, 0.371]} {'stable': {'OK': 45, 'REVIEW': 4, 'ROLLBACK': 3, 'QUARANTINE': 8}, 'degraded': {'OK': 9, 'REVIEW': 0, 'ROLLBACK': 47, 'QUARANTINE': 4}, 'injected': {'OK': 10, 'REVIEW': 7, 'ROLLBACK': 3, 'QUARANTINE': 40}}
[(3, 0.115, 0.159, 0.919), (5, 0.134, 0.072, 0.934), (10, 0.114, 0.077, 0.943), (15, 0.11, 0.079, 0.945), (20, 0.108, 0.082, 0.946), (30, 0.104, 0.082, 0.948), (40, 0.101, 0.087, 0.95), (60, 0.1, 0.1, 0.951)]
34
```
