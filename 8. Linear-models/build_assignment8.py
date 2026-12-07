from pathlib import Path
import json, platform
import numpy as np, pandas as pd
from scipy.stats import beta
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parent; O=ROOT/'.tmp/linear-models'; F=O/'figures'
s=json.loads((O/'summary.json').read_text(encoding='utf-8'))
dev=pd.read_csv(O/'development_metrics.csv',index_col=0); th=pd.read_csv(O/'thresholds.csv').sort_values('threshold'); ci=pd.read_csv(O/'test_bootstrap.csv',index_col=0)
rc=pd.read_csv(O/'coefficients_reference.csv'); audit=pd.read_csv(O/'data_audit.csv'); norms=pd.read_csv(O/'normality_diagnostics.csv'); rep=pd.read_csv(O/'repeated_cv.csv'); boot=pd.read_csv(O/'coefficient_bootstrap.csv'); stress=pd.read_csv(O/'skew_stress.csv',index_col=0)
d=Document(); sec=d.sections[0]; sec.page_height=Cm(29.7);sec.page_width=Cm(21);sec.top_margin=Cm(2);sec.bottom_margin=Cm(1.8);sec.left_margin=Cm(2.2);sec.right_margin=Cm(2.2)
def font(style,name,size,bold=False):
 st=d.styles[style];st.font.name=name;st.font.size=Pt(size);st.font.bold=bold;st.font.color.rgb=RGBColor(0,0,0);st.element.rPr.rFonts.set(qn('w:eastAsia'),name)
font('Normal','宋体',11);font('Title','黑体',22);font('Heading 1','黑体',14);font('Heading 2','黑体',12);font('Caption','宋体',9)
for st in ['Normal','Title','Heading 1','Heading 2','Caption']:
 pf=d.styles[st].paragraph_format;pf.space_after=Pt(6);pf.line_spacing=1.18
for st in ['Heading 1','Heading 2']:d.styles[st].paragraph_format.keep_with_next=True
def p(text='',style=None):
 x=d.add_paragraph(text,style);x.paragraph_format.widow_control=True;return x
def h(text):p(text,'Heading 1')
def sub(text):p(text,'Heading 2')
def new():d.add_page_break()
def fig(name,caption,width=16.3):
 x=p();x.alignment=1;x.paragraph_format.space_after=Pt(1);x.add_run().add_picture(str(F/(name+'.png')),width=Cm(width));x.paragraph_format.keep_with_next=True
 x=p(caption,'Caption');x.alignment=1
def table(headers,rows,widths=None):
 t=d.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 if widths:
  for c,w in zip(t.columns,widths):c.width=Cm(w)
 for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
 for row in rows:
  for c,v in zip(t.add_row().cells,row):c.text=str(v)
 for i,row in enumerate(t.rows):
  for j,cell in enumerate(row.cells):
   if widths:cell.width=Cm(widths[j])
   cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   tcPr=cell._tc.get_or_add_tcPr(); borders=OxmlElement('w:tcBorders')
   for edge in ['top','left','bottom','right','insideH','insideV']:
    z=OxmlElement('w:'+edge);z.set(qn('w:val'),'nil');borders.append(z)
   for edge,sz in ([('top','10'),('bottom','6')] if i==0 else [('bottom','10')] if i==len(t.rows)-1 else []):
    z=OxmlElement('w:'+edge);z.set(qn('w:val'),'single');z.set(qn('w:sz'),sz);z.set(qn('w:color'),'000000');borders.append(z)
   tcPr.append(borders)
   for pp in cell.paragraphs:
    pp.alignment=1;pp.paragraph_format.space_before=Pt(3);pp.paragraph_format.space_after=Pt(3);pp.paragraph_format.line_spacing=1.05
    for r in pp.runs:r.font.size=Pt(9);r.bold=i==0
  pr=row._tr.get_or_add_trPr();z=OxmlElement('w:cantSplit');pr.append(z)
 z=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(z)
 p().paragraph_format.space_after=Pt(1)
 return t
def fmt(x):return f'{x:.3f}'
footer=sec.footer.paragraphs[0];footer.alignment=1
r=footer.add_run();fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');r._r.addnext(fld)
p('线性模型与心脏病分类实验报告','Title').alignment=1
p('第八讲作业  LDA 与 Logistic Regression 的概率建模与方法选择').alignment=1
h('摘要')
p(f'本实验以文件夹中的 270 条心脏病教学记录为对象，比较条件概率模型 Logistic regression 与生成式模型 LDA。按照固定随机种子 2026 分层划分 216 条开发记录和 54 条锁定测试记录，采用训练折内插补、标准化及分类编码，比较排序能力、概率误差、阈值代价和解释稳定性。开发集五折折外 AUC 分别为 {dev.loc["Logistic","AUC"]:.3f} 和 {dev.loc["LDA","AUC"]:.3f}，Brier 分数分别为 {dev.loc["Logistic","Brier"]:.3f} 和 {dev.loc["LDA","Brier"]:.3f}。按 5×FN+FP 的预设代价，Logistic 的开发集阈值网格选择 0.1；冻结后测试 AUC 为 0.847，FN=0、FP=18。结果支持在该教学任务中采用正则化 Logistic，但小样本、缺失及站点混合限制了临床和因果解释。')
p('关键词  条件概率  生成式模型  无泄漏验证  概率校准  错误代价')
h('作业范围与证据核对')
p('我以 student-worksheet 的九项任务为主体，对照 README、experiment-design、teacher-reference、数据说明、15 页课堂幻灯片和主实验 Notebook，补充课后五题、参数量计算、CERB 与退出卡。课堂材料的“八个核心问题”是知识点归纳，不意味着可以省略工作单的第九项任务。')
table(['核对项目','实际发现及处理'],[['数据描述','实际 CSV 有缺失；以数据审计结果为准'],['变量排除','补充排除 sample_id；保留 13 个指定输入'],['交叉验证','主 Notebook 五折；补充五次重复五折验证'],['Notebook 缺项','补齐 bootstrap 近重复变量与假设压力实验'],['编码说明','主实验完整 one-hot；另做参照编码解释'],['测试开放','获得允许后先保存冻结方案 再打开测试']],[3.2,13])
p('报告按任务顺序组织。每项内容先给出理论预想或待检验命题，再说明实验设计和证据。这里的“预想”是理论出发点；不把事后整理的表述伪装为已留存时间戳的课堂记录。')
new();h('一 方法与检验原理导读')
sub('1 从评分到概率')
p('Logistic 先计算 z=β₀+Σⱼxⱼβⱼ，再用 p=1/(1+exp(−z)) 得到条件概率。logit(p)=ln[p/(1−p)]=z。例：z=0 时 p=0.5；z=ln 3 时 p=0.75。LDA 则先估计每类的特征密度和类别先验，再以 pₖ=πₖfₖ(x)/Σₗπₗfₗ(x) 归一化。因此，二者都能输出 posterior，但概率的建模入口不同。')
sub('2 评价指标的实际计算')
p('混淆矩阵以实际类别为行、预测类别为列。敏感度=TP/(TP+FN)，特异度=TN/(TN+FP)，精确率=TP/(TP+FP)。ROC-AUC 等价于随机抽取一名阳性和一名阴性时，阳性评分较高的概率，平分时计半分。PR 指标使用 average precision，即 Σₖ(Rₖ−Rₖ₋₁)Pₖ；本文标为 AP，并非梯形积分的 PR-AUC。')
p('Brier=(1/n)Σᵢ(pᵢ−yᵢ)²；log loss=−(1/n)Σᵢ[yᵢln pᵢ+(1−yᵢ)ln(1−pᵢ)]。例如实际阳性但 p=0.2，Brier 为 0.64，log loss 为 1.609；若 p=0.8，分别降为 0.04 和 0.223。校准曲线把预测概率分箱，对比箱内平均预测与实际阳性比例。Brier 同时受校准和区分影响，不能单凭一个 Brier 值证明校准良好。')
sub('3 交叉验证与 bootstrap')
p('五折交叉验证每次用四折训练，预测未参与拟合的一折，合并后得到每人一条折外概率。额外以种子 2026–2030 重复五折，检查划分敏感性。Bootstrap 则有放回抽取 n 条记录，重复拟合或重算指标，用第 2.5% 和 97.5% 分位数描述不确定性。系数实验重新拟合 300 次；测试指标只重采样固定模型的测试预测 2000 次，不重新选模型或阈值。')
sub('4 分布诊断与假设压力')
p('Shapiro–Wilk 统计量 W=(Σᵢaᵢx₍ᵢ₎)²/Σᵢ(xᵢ−x̄)²，比较有序样本与正态次序统计量；小 p 值提示单变量非正态，但不等同于模型失效。偏度以标准化三阶中心矩度量不对称。共享协方差的诊断采用两类协方差矩阵之差的 Frobenius 范数相对于平均矩阵范数的比例；它是描述量，没有配套显著性阈值。本文不对不适合稀疏虚拟变量及秩亏矩阵的多元协方差检验作机械推断。')
fig('02_principles','图 1 概率转换与参数规模  图中文字均为黑色  曲线采用马卡龙配色',15)
new();h('二 任务一与任务二 模型对象和线性边界')
sub('任务一 对象 参数 目标')
p('理论预想：相同的线性边界不意味着相同的概率假设。本项采用解析对照，不需要先运行数据来决定理论答案。')
table(['问题','Logistic regression','LDA'],[['直接建模','P(Y=1|X=x)','X|Y=k 的分布及类别先验'],['主要参数','截距 β₀ 与系数 β','μ₀ μ₁ 共享 Σ 先验 π'],['估计关系','特征与标签的条件关系','各类内特征均值 相关与类比例'],['目标','最小化交叉熵及正则项','估计高斯类条件分布参数'],['概率来源','线性 log-odds 经 sigmoid','高斯密度乘先验 再 Bayes 归一化']],[3,6.6,6.6])
p('Logistic 流程：输入 x → 训练所得 β₀ 与 β → z → sigmoid → P(Y=1|x)。LDA 流程：输入 x → 两类高斯密度 f₀(x)、f₁(x) 与先验 π₀、π₁ → Bayes 归一化 → P(Y=k|x)。共同点是最终得到类别概率并据阈值行动；真正不同的是直接拟合条件概率，还是先拟合类别内分布。')
p('初始选择规则：若类内分布近似高斯、共享协方差较合理且维度相对样本量较低，优先检验 LDA；若变量类型混合、分布偏离明显，且目标是估计风险概率与代价敏感决策，则优先检验带正则化的 Logistic，同时仍需检查线性 log-odds 和概率校准。')
sub('任务二 共同评分的含义与边界移动')
p('z=β₀+xᵀβ 中，x 是编码后的输入，β 为各输入的权重，β₀ 为截距；z=c 是特征空间中的超平面。Logistic 的 z 是 log-odds。LDA 比较 δ₁(x)−δ₀(x)，在共享协方差下同样是线性函数，经过归一化可转为二类 posterior。线性评分形式一致，不表示两种方法估计了相同的参数。')
p('当判为阳性的规则为 p≥t，Logistic 边界为 β₀+xᵀβ=ln[t/(1−t)]。阈值从 0.5 降至 0.1，右侧由 0 降至 −2.197，边界沿法向平行移动，阳性区域扩大；β₀ 和 β 不变，原概率与 AUC 不变。LDA 的 posterior 阈值变化也会调整判别分数差的截点。')
p('解释系数之前必须说明四件事：连续变量单位、是否标准化、分类变量参照、同时控制的其他变量。年龄按标准差计的 β，与血脂按原始单位计的 β 不能直接比较。完整 one-hot 中各水平的单项 β 也不是相对于一个已删去的参照水平。')
new();h('三 任务三与任务四 目标函数和参数量')
sub('任务三 Logistic 的估计目标与 OR')
p('给定训练样本，最小化 L(β)=−Σᵢ[yᵢln pᵢ+(1−yᵢ)ln(1−pᵢ)]，即最大化独立伯努利条件似然。无惩罚时梯度为 Xᵀ(p−y)，优化器反复调整系数以减少预测与标签之间的系统偏差。本 Notebook 实际使用默认 L2 正则化，C=1；因此拟合目标还含系数平方惩罚，不能把运行结果称为无惩罚极大似然估计。')
p('对于 OR=exp(βⱼ)，含义是在其他变量固定时，输入 xⱼ 增加一个建模单位，结局 odds 乘以 OR。若 OR=2、原概率 p₀=0.2，则原 odds=0.25，新 odds=0.5，新概率 p₁=0.5/1.5=0.333；并非 0.4。一般 p₁=OR×p₀/(1−p₀+OR×p₀)。这是条件关联，不能自动解释成干预因果效应。')
sub('参数量 按本次实际编码计算')
p('五个连续变量加八个分类变量。分类水平数依次为 sex 2、cp 4、fbs 2、restecg 3、exang 2、slope 3、ca 4、thal 3，合计 23 个虚拟列。完整 one-hot 维度为 5+23=28；drop-first 则为 5+(23−8)=20。完整虚拟列存在和为一的约束；含截距时，不能把所有名义参数都视为独立自由参数。L2 给出一个受惩罚约束的表示，但不会改变这一设计矩阵事实。')
table(['编码方式','d','Logistic 名义参数','LDA 均值','共享协方差','独立先验','LDA 合计'],[['完整 one-hot',28,29,56,406,1,463],['参照编码',20,21,40,210,1,251]],[3.1,0.7,3.3,2,2.5,2,2.6])
sub('任务四 LDA 的生成假设与线性推导')
p('LDA 假设 X|Y=k~N(μₖ,Σ)。μₖ 表示类别中心，Σ 表示共同的尺度与相关结构，πₖ 表示先验频率。样本类均值和合并类内协方差提供估计，结合先验得到 posterior。类判别函数为 δₖ(x)=xᵀΣ⁻¹μₖ−½μₖᵀΣ⁻¹μₖ+ln πₖ。两类对数密度中共有的 −½xᵀΣ⁻¹x 抵消，留下线性边界。')
p('二类 d 维 LDA 的名义参数数为 2d+d(d+1)/2+1；QDA 为 2d+d(d+1)+1，d=28 时为 869，d=20 时为 461。类别各用自己的协方差一般产生二次边界，也把协方差估计负担分到更少样本上，可能增加方差。完整 one-hot 后矩阵秩亏，表中是形式参数计数而非实际可识别自由度；本次中心化矩阵秩为 20，默认 SVD LDA 不直接求秩亏矩阵的普通逆。')
new();h('四 任务五 数据审计与无泄漏流程')
sub('实验设计与实际数据')
p('理论预想：先检查真实字段和缺失，再讨论模型假设。实验对 CSV 的类型、唯一值、结局及缺失作全量审计；模型仅使用指定的 13 个变量。全表计 270 行、18 列，阳性 120 例（44.44%），阴性 150 例（55.56%）。开发集 216 例（阳性 96、阴性 120）；测试集 54 例（阳性 24、阴性 30）。')
fig('01_audit','图 2 实际结局比例与缺失分布  与说明文件的无缺失表述不一致')
table(['类型','字段','建模处理'],[['连续','age trestbps chol thalach oldpeak','中位数插补 再标准化'],['分类','sex cp fbs restecg exang slope ca thal','众数插补 再 one-hot'],['排除输入','sample_id record_id','身份或记录编号 无可推广意义'],['排除输入','site','按课程固定输入排除 且有站点代理风险'],['排除输入','num heart_disease_present','原始诊断等级及目标 造成标签泄漏']],[2.2,9,5])
p('实际缺失单元格共 557 个：trestbps 22、chol 9、fbs 25、thalach 21、exang 21、oldpeak 24、slope 103、ca 181、thal 151。ca 缺失率 67.0%，thal 为 55.9%；简单众数插补会弱化真实变异。因此“缺失已处理为无缺失”的资料表述不适用于当前文件。审计还应警惕 chol 等字段中的零值可能是异常或缺失编码；主实验遵循原代码保留，不在看过测试后新增清洗规则。')
sub('无泄漏流程')
p('先固定开发与测试划分 → 在开发集内划分训练折和验证折 → 只以训练折拟合中位数、众数、均值、标准差与类别编码器 → 拟合训练折模型 → 用同一预处理转换验证折并预测 → 汇总折外证据 → 在开发集选择阈值 → 冻结完整方案 → 开发集全量拟合 → 一次性评价锁定测试。')
p('若先在全数据上标准化，验证或测试折已参与均值和标准差估计；即使未使用标签，也让评估不再严格独立。分类编码及缺失插补同理。原代码的 prevalence baseline 为开发集常数 96/216；补充实验改用折内训练比例，避免验证折标签参与基线拟合。两者数值差异会在比较部分明确标注。')
new();h('五 任务六 模型假设的预测后果')
sub('实验设计与预想')
p('在同一五折分层划分下比较 prevalence baseline、Gaussian NB、LDA 和 L2 Logistic。前三种生成式或频率方法与条件概率损失形成对照。预想 NB 的条件独立假设和连续高斯假设较强，LDA 会受混合变量与协方差估计影响；这些是待检验命题，不预先保证谁胜出。所有指标均来自折外概率，固定阈值先取 0.5。')
table(['模型','ROC AUC','AP','Brier','Log loss','FN','FP','5FN+FP'],[[k,*[fmt(dev.loc[k,c]) for c in ['AUC','AP','Brier','LogLoss']],int(dev.loc[k,'FN']),int(dev.loc[k,'FP']),int(dev.loc[k,'Cost'])] for k in dev.index],[3,1.9,1.8,1.8,2,1.4,1.4,2])
fig('03_discrimination','图 3 同一开发集五折折外概率的 ROC 与 PR  AP 使用平均精确率定义')
p('Logistic 的 AUC=0.831、AP=0.767，LDA 分别为 0.810 和 0.758；差距不大，不能把一次划分的点估计称为统计显著优势。Logistic 的 Brier=0.172、log loss=0.530，低于 LDA 的 0.192 和 0.619。Gaussian NB 的 log loss=3.586，提示部分错误概率过于自信；良好排序与可靠概率不是同一问题。')
p('原 Notebook 常数基线 AUC=0.500，Brier=0.247，log loss=0.687。本表折内基线 AUC≈0.496，来自不同折的训练类比例略有差异，不代表存在真实反向信号。基线以类别比例给概率，既不使用个体特征，也无分类系数。')
p('若 LDA 的 AUC 略高，我仍需检查校准、Brier、log loss、代价、区间及划分稳定性，再考虑类内高斯与共享协方差是否近似合理。反过来，Logistic 的 AUC 略高也不否认生成式假设的价值；若条件满足，LDA 的结构性约束仍可能在更合适的数据上降低估计方差。')
new();h('五 任务六的补充 校准与划分稳定性')
fig('04_calibration','图 4 校准曲线与概率误差  每箱约五分之一开发样本  不作独立外部校准证明')
sub('概率从哪里来 以及假设承受了什么压力')
table(['维度','Logistic','LDA 与 Gaussian NB'],[['概率来源','最小化条件概率损失','类条件密度乘先验 后归一化'],['参数规模','主编码名义 29 项','LDA 名义 463 项 NB 约 4d+1'],['假设压力','加性线性 log-odds','LDA 共享高斯协方差 NB 条件独立'],['目标函数','交叉熵加 L2 惩罚','高斯分布的参数估计'],['预测证据','排序及概率误差均需报告','不由假设标签直接决定表现']],[2.6,6.9,6.9])
sub('重复分层交叉验证的补充设计')
p('按 experiment-design 的重复分层交叉验证要求，以 2026–2030 五个固定种子分别执行五折，每次合并一组完整折外预测；模型和预处理不变。下表为五次完整折外评价的均值与样本标准差，属于划分敏感性描述；重复之间共享数据，标准差不是独立样本标准误，也不是置信区间。阈值仍使用已冻结的 0.1，不在每次重复中重新调参。')
rr=rep.groupby('model')[['AUC','Brier','Cost']].agg(['mean','std'])
table(['模型','AUC 均值±SD','Brier 均值±SD','代价 均值±SD'],[[k,*[f'{rr.loc[k,(c,"mean")]:.3f} ± {rr.loc[k,(c,"std")]:.3f}' for c in ['AUC','Brier','Cost']]] for k in rr.index],[3,4.4,4.4,4.4])
p('Logistic 的平均区分和概率误差更有利，但两模型在该阈值下的平均代价接近，不能声称 Logistic 在每一个临床决策目标上均占优。校准曲线只有 216 条折外记录且分箱粗糙，不足以给出精密的校准斜率或跨站点风险保证。')
new();h('六 任务七 阈值与错误代价')
sub('实验设计')
p('预先指定 Logistic 为阈值实验候选。用开发集五折折外概率，在 0.1、0.2、…、0.9 的固定网格计算 5FN+FP；若代价并列，选较低阈值。理论预想是降低阈值会减少漏诊、增加误报。模型参数与原始概率不随网格点改变。选择阈值的折外代价仍受到选择乐观性影响，最终应由独立锁定测试评价。')
table(['阈值','敏感度','特异度','精确率','FN','FP','代价'],[[f'{r.threshold:.1f}',*[fmt(r[c]) for c in ['Sensitivity','Specificity','Precision']],int(r.FN),int(r.FP),int(r.Cost)] for _,r in th.iterrows()],[1.6,2.5,2.5,2.5,1.8,1.8,2.5])
fig('05_threshold','图 5 预设阈值网格中的代价与错误变化  虚线标出冻结阈值 0.1')
p('选择 0.1 后开发集 TP=94、FN=2、TN=38、FP=82，敏感度=94/96=0.979，特异度=38/120=0.317，精确率=94/176=0.534，代价=5×2+82=92；默认 0.5 的代价为 193。漏诊高代价使低阈值成为合理选择，但误报数量必须与漏诊一并报告。')
p('如果概率完全校准且只有两类错误代价，则预测阳性期望损失为 1−p，预测阴性为 5p，理论阈值是 1/6≈0.167。经验网格选择 0.1，与有限样本、网格离散和概率校准偏差有关，不是普遍最优临床阈值。不得用测试集尝试其他阈值，否则测试集变为新的调参集。')
new();h('七 任务八 系数 OR 与近重复变量')
sub('实验设计与解释单位')
p('主模型保留完整 one-hot，另外以 drop-first 拟合 L2 Logistic，只用于解释参照组，不替换冻结模型。连续变量单位为训练开发集插补后一个标准差；分类参照依次为 sex=0、cp=1、fbs=0、restecg=0、exang=0、slope=1、ca=0、thal=3。类别临床文字定义未在当前说明中逐项完整给出，因此按代码水平报告，不擅自编造名称。')
fig('09_coefficients','图 6 参照编码解释模型的系数  正负方向不等同于因果作用')
age=rc[rc.feature=='num__age'].iloc[0]
p(f'完整条件解释示例：在这份开发数据的参照编码 L2 Logistic 中，年龄增加一个建模标准差，且其他编码变量保持不变时，患病 odds 约乘以 exp({age.beta:.3f})={age.OR:.3f}。这是经插补和标准化后的条件关联，既不是每增加一岁对应的效应，也不是概率倍数。参照编码和完整编码的惩罚表示不同，因此它们并非数值上完全等价的正则化拟合。')
sub('近重复变量与 bootstrap 设计')
p('仅在开发集构造 age_copy=age+ε，ε 为标准差 0.1 岁的高斯噪声。固定随机种子，使用相同五折评估加入副本前后的概率。随后对开发记录有放回重采样 300 次，每次重新拟合预处理及 L2 模型，记录原模型年龄、含副本模型年龄、副本系数与两项之和。')
quant=boot.quantile([.025,.5,.975])
table(['系数','中位数','2.5%','97.5%'],[[name,*[f'{quant.loc[v,c]:.3f}' for v in [.5,.025,.975]]] for c,name in zip(boot.columns,['原模型年龄','副本模型年龄','年龄副本','年龄两项和'])],[6,3.4,3.4,3.4])
p(f'加入副本后折外 AUC={s["duplicate_metrics"]["AUC"]:.3f}，Brier={s["duplicate_metrics"]["Brier"]:.3f}，与原模型 0.831 和 0.172 接近；两组概率相关系数={s["duplicate_prediction_correlation"]:.5f}。这说明近重复输入在当前 L2 设置下没有显著改变整体预测，但年龄权重在两项之间重新分配。不能把单个系数变化直接解释为疾病机制改变。')
new();h('七 任务八的补充 稳定性与 LDA 假设诊断')
fig('07_stability','图 7 配对 bootstrap 系数分布与折外概率  箱线图省略离群点但统计量使用全样本')
p('应按实际结果修订预想：L2 会约束共线变量系数，两个近重复系数可能均较稳定，不能为了验证“共线性必然使系数爆炸”而声称观察到了巨大方差。高相关输入使个别系数的独立含义变弱，即使其数值受到正则化约束。原模型年龄的 bootstrap 区间跨过零，年龄单项方向解释本身就存在不确定性。')
sub('类内分布与共享协方差检查')
p('诊断只使用开发数据；连续变量在各类别内以原始非缺失观测做 Shapiro–Wilk 与偏度描述。离散虚拟变量不可能严格服从连续多元高斯；单变量检验未拒绝也不能证明多元正态。多次诊断不作未经校正的总体显著性宣告。')
table(['变量','Y=0 偏度','Y=0 p','Y=1 偏度','Y=1 p'],[[c,fmt(norms[(norms.variable==c)&(norms.group==0)].iloc[0]['skew']),f'{norms[(norms.variable==c)&(norms.group==0)].iloc[0]["p"]:.2g}',fmt(norms[(norms.variable==c)&(norms.group==1)].iloc[0]['skew']),f'{norms[(norms.variable==c)&(norms.group==1)].iloc[0]["p"]:.2g}'] for c in ['age','trestbps','chol','thalach','oldpeak']],[3.2,3.3,3.3,3.3,3.3])
p(f'用主模型预处理后的开发数据估计两类协方差，相对差异 ‖Σ₁−Σ₀‖F/‖(Σ₁+Σ₀)/2‖F={s["covariance_relative_difference"]:.3f}，提示两类经验协方差存在明显差异；该量受尺度、插补和抽样误差影响，不能套用固定接受阈值。开发集类内样本仅 96 和 120，而完整编码名义协方差参数达 406，说明必须注意秩、正则化和估计方差。')
new();h('七 任务八的补充 偏态压力实验')
sub('实验设计与结果')
p('在开发集固定将 oldpeak 变换为 exp(min(oldpeak,6))，其他输入和缺失位置不变；再执行同一五折、同一预处理及同一冻结阈值。变换没有依据测试标签选择。它人为增强长尾并改变模型可表示的关系，因此属于压力实验，不能把所有性能变化都唯一归因于高斯假设。Logistic 的线性 log-odds 同样可能受非线性变换影响。')
fig('08_assumptions','图 8 类内 oldpeak 分布与偏态压力下的 Brier  比较采用开发集固定划分')
table(['数据条件','模型','AUC','Brier','Log loss','冻结阈值代价'],[[cond,k,*[fmt(frame.loc[k,c]) for c in ['AUC','Brier','LogLoss']],int(frame.loc[k,'Cost']) if cond=='偏态压力' else int(rep[(rep.seed==2026)&(rep.model==k)].iloc[0].Cost)] for cond,frame in [('原始',dev),('偏态压力',stress)] for k in ['Logistic','LDA']],[3,3,2.3,2.3,2.4,3.4])
p('Logistic 在压力下 AUC 从 0.831 降至 0.816，Brier 从 0.172 增至 0.175，冻结阈值代价从 92 增至 119；LDA 的 AUC 从 0.810 变为 0.806，Brier 从 0.192 降至 0.189，但代价从 102 增至 108。排序、概率误差和阈值代价可以向不同方向变化，假设偏离不是一个机械的接受或拒绝开关。')
p('方法选择应比较偏离程度、概率和排序质量、错误代价及结果稳定性。正态检验 p 值不能代替验证；某个 Brier 改善也不能证明生成假设正确。若要研究缺失机制、站点泛化或替代非线性形式，应在新开发方案中预先定义实验，并用新的独立测试数据验证。')
new();h('八 任务九 冻结方案与锁定测试')
sub('冻结记录与一次性评价')
p('冻结模型为 LogisticRegression，默认 L2、C=1、max_iter=3000；五个数值输入训练集内中位数插补及 StandardScaler，八个分类输入训练集内众数插补及完整 one-hot；不输入任何 ID、site、num 或目标列。分层 80/20，种子 2026；开发集五折折外阈值网格选择 0.1；错误代价 5FN+FP。冻结文件在第一次预测测试集前写入，记录数据 SHA-256、模型、指标与阈值。测试开放已获准，之后未依测试结果调整规则。')
table(['测试指标','点估计','bootstrap 95% 区间'],[[c,fmt(ci.loc[c,'estimate']),f'[{ci.loc[c,"lower"]:.3f}, {ci.loc[c,"upper"]:.3f}]'] for c in ['AUC','AP','Brier','LogLoss','Sensitivity','Specificity','Precision','Cost']],[5,4,7.4])
fig('06_confusion','图 9 同一冻结阈值下的开发折外与测试混淆矩阵  两者样本量不同')
p('测试集 TN=12、FP=18、FN=0、TP=24：敏感度=24/24=1.000，特异度=12/30=0.400，精确率=24/42=0.571，代价=18。测试集阳性仅 24 条。普通 bootstrap 对这批零漏诊记录重采样时不会产生新的漏诊，因此敏感度区间退化为 [1,1]，这不是总体敏感度确定为 100%。')
lo=beta.ppf(.025,24,1)
p(f'作为边界情况下的补充，24/24 的双侧 Clopper–Pearson 95% 二项区间为 [{lo:.3f},1.000]。即使这个区间也依赖抽样独立和目标总体条件；教学抽样、站点混合与选择过程限制其外推。表内 bootstrap 是固定模型在当前测试样本上的条件不确定性，不包含重新开发、阈值选择或跨医院分布迁移的全部变异。')
new();h('八 任务九的解答 CERB')
sub('Claim 方法选择主张')
p('在当前教学数据、固定 13 个输入和漏诊代价高于误报的目标下，我选择正则化 Logistic 作为冻结方法。理由是它直接对条件概率优化，在开发验证中的排序和概率误差更有利，并且对混合变量无需完整指定类内高斯分布。这个主张是针对当前协议的条件判断，不是宣布 Logistic 普遍优于 LDA。')
sub('Evidence 区分与概率证据')
p('同一五折折外结果显示 Logistic 的 AUC=0.831、AP=0.767，LDA 为 0.810、0.758；Brier 分别为 0.172 和 0.192，log loss 为 0.530 和 0.619。五次重复五折中 Logistic 的平均 AUC 为 0.836，LDA 为 0.825。测试 AUC=0.847，其 bootstrap 区间约为 [0.735,0.944]，区间较宽；这些证据支持有区分能力，但不足以证明两个方法存在稳定的总体显著差异。')
sub('Evidence 错误代价证据')
p('开发集阈值从 0.5 改为冻结的 0.1 后，Logistic 的代价由 193 降至 92，敏感度由 0.646 提高到 0.979，同时特异度降至 0.317。测试在同一阈值下出现 18 次误报和 0 次漏诊。由此可以说明低阈值执行了更重视少漏诊的策略，但不能用较高敏感度掩盖误报负担，更不能直接把当前代价数当作真实临床净获益。')
sub('Reasoning 假设与稳定性的连接')
p('本次 557 个缺失单元格、多个离散水平以及 oldpeak 的类内偏态，对理想的多元高斯与共享协方差构成压力。LDA 完整编码的名义参数数为 463，矩阵秩仅为 20，必须理解 SVD 的约束处理。Logistic 也并非无假设：加性线性 log-odds、插补策略与正则化都可能影响概率。近重复年龄实验的预测相关系数约 0.99998，却改变了年龄权重分配，说明预测相近不等于每个条件解释具有独立、稳定的含义。')
sub('Boundary 成立条件与外推边界')
p('一个 OR 只在单位、参照水平、其他变量固定以及当前编码和拟合方式下成立；LDA posterior 依赖高斯类密度、共享协方差和先验的近似适用；一次模型差异还依赖当前抽样与划分。本数据来自教学整理，不能支持致病因果、临床部署、跨医院有效性或人群真实患病率结论。下一步需要独立医院和时间外验证、缺失机制与零值编码核查、外部校准、阈值净获益评价及前瞻性影响研究；因果结论还需明确识别假设与专门研究设计。')
new();h('九 课后五题与退出卡')
sub('课后题一 建模对象 概率与目标')
p('Logistic 直接建模 P(Y|X)，由线性 log-odds 经 sigmoid 输出概率，以条件似然或交叉熵加惩罚估计参数。LDA 建模 P(X|Y=k) 和类别先验，以类均值和共享协方差估计高斯密度，再由 Bayes rule 输出 posterior。两者都可以有线性边界，但建模对象和估计路径不同。')
sub('课后题二 one-hot 与参数膨胀')
p('快速增加的是共享协方差中的 d(d+1)/2 项；本例 d=28 时达 406 个形式参数，而 Logistic 只有 28 个权重加一个截距。小样本时协方差估计方差增大，完整虚拟编码还存在秩亏。应结合有效秩、收缩或降维以及验证表现判断，不应把名义参数数机械等同于可识别自由度。')
sub('课后题三 OR 不等于概率倍数')
p('OR=2 使 odds=p/(1−p) 翻倍。原概率 0.2 时新概率为 0.333；原概率 0.5 时新概率为 0.667。由于 odds 到概率的映射非线性，概率比依赖基线风险。OR 还必须附带单位、参照和控制变量说明。')
sub('课后题四 各类评价为何不能互相替代')
p('AUC 衡量排序，单调改变概率不会改变排序却可能严重损害校准；Brier 和 log loss 反映概率质量，但不能告诉我某个行动阈值会漏掉多少阳性。FN、FP 和代价依赖阈值，本实验只改阈值便把开发代价从 193 改为 92，AUC 仍是 0.831。因此区分、校准和行动错误必须并列报告。')
sub('课后题五 依据目标和假设选择方法')
p('当类内分布近似高斯、协方差相近且有效维度较低时，我优先考察 LDA 的生成结构是否带来稳定估计；当混合输入、偏态和高缺失更突出且重点是个体风险与代价决策时，我优先考察正则化 Logistic。最终选择还必须得到折外概率、校准、代价和稳定性证据支持，不能只按单次 AUC 排名。')
sub('退出卡')
p('我能够区分两种概率来源，并用交叉熵与 Bayes 归一化分别解释模型。我会在看模型前核对数据文件，在训练折内拟合预处理，并把模型选择与阈值选择分开。我仍需进一步学习缺失非随机、跨站点偏差、校准斜率与嵌套验证；这些不确定性不能靠多画一条 ROC 曲线消除。')
new();h('附录 可复现性与完整系数记录')
p('运行入口为 run_assignment8.py，主 Notebook 的已运行副本为 notebooks/linear-models-lab-completed.ipynb，补充入口为 notebooks/assignment8-supplement.ipynb。全部数值、冻结记录、预测和图表保存在 .tmp/linear-models。原始工作单及课程源文件保留；另存 student-worksheet-completed.md 作为工作单答案文本。报告引用的是本地课程资料与本次实际计算，不援引外部临床有效性证据。')
import sklearn, scipy, matplotlib
p(f'环境：Python {platform.python_version()}；NumPy {np.__version__}；pandas {pd.__version__}；scikit-learn {sklearn.__version__}；SciPy {scipy.__version__}；Matplotlib {matplotlib.__version__}。随机源固定为 2026；bootstrap 与近重复噪声共用固定生成器，完整运行脚本即可重现其调用顺序。')
p('附表 参照编码 Logistic 的全部系数与 OR  仅用于解释  不替换冻结主模型','Caption')
table(['编码输入','β','exp β'],[[r.feature,f'{r.beta:.4f}',f'{r.OR:.4f}'] for _,r in rc.iterrows()],[9.4,3.5,3.5])
p('说明：完整 one-hot 主模型的 28 项系数另存 coefficients_full_onehot.csv；参照编码的 20 项系数用于上表。Bootstrap 表给年龄的重采样分布，未将全部系数的点估计误标为显著性检验，也没有把受惩罚系数套用未经验证的常规 Wald 区间。')
# Force every run and relevant style to explicit black, including Latin fonts.
for pp in d.paragraphs:
 for r in pp.runs:r.font.color.rgb=RGBColor(0,0,0)
for t in d.tables:
 for row in t.rows:
  for c in row.cells:
   for pp in c.paragraphs:
    for r in pp.runs:r.font.color.rgb=RGBColor(0,0,0)
for node in list(d.styles.element.iter(qn('w:pBdr'))):node.getparent().remove(node)
for node in list(d.element.iter(qn('w:pBdr'))):node.getparent().remove(node)
out=ROOT/'作业第八讲.docx';d.save(out)
md=['# 第八讲已完成工作单','']
for el in d.element.body:
 if el.tag==qn('w:p'):
  text=''.join(el.itertext())
  # Extract w:t only to avoid duplicate text from lxml wrappers.
  text=''.join(el.xpath('.//w:t/text()'))
  if text:md.extend([text,''])
 elif el.tag==qn('w:tbl'):
  rows=[]
  for tr in el.xpath('./w:tr'):
   rows.append([''.join(tc.xpath('.//w:t/text()')) for tc in tr.xpath('./w:tc')])
  if rows:
   md.append('| '+' | '.join(rows[0])+' |');md.append('| '+' | '.join(['---']*len(rows[0]))+' |')
   md.extend('| '+' | '.join(r)+' |' for r in rows[1:]);md.append('')
(ROOT/'student-worksheet-completed.md').write_text('\n'.join(md),encoding='utf-8')
print(out)

