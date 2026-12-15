from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json, io, base64, hashlib

def build():
    z=io.BytesIO()
    with ZipFile(z,'w',compression=ZIP_DEFLATED) as f:
        for script in sorted(Path('dicelab').glob('*.py')):f.write(script)
        for d in ['docs/protocol.md','docs/budget.md','docs/bluff.md','run_grid.sh']:f.write(d)
    data=z.getvalue()
    Path('DiceLab-src.zip').write_bytes(data)
    cells=[]
    def write(kind,s):
        c=dict(cell_type=kind,source=s.splitlines(True),metadata={},id='cell-'+str(len(cells)))
        if kind=='code':c.update(outputs=[],execution_count=None)
        cells.append(c)
    def md(s):write('markdown',s)
    def code(s):write('code',s)
    md('''# DiceLab ・ 双人五骰实验
在 Colab 中选择 GPU 运行时。下方内嵌的是本版本源码，无须克隆仓库，无个人数据。请先做基准。完整九组训练每组 3,072,000 局，每 100 轮保存。修改 TASKS 可只跑一组。重连后依次执行环境与存储单元，已完成的模型会跳过，未完成的训练从最近的检查点继续。''')
    code("""import os, sys, base64, zipfile, hashlib, io, subprocess, pathlib, torch
from pathlib import Path
assert torch.cuda.is_available(), '请选择 GPU 运行时'
print(torch.cuda.get_device_name(0), torch.__version__)
code = base64.b64decode('"""+base64.b64encode(data).decode()+"""')
assert hashlib.sha256(code).hexdigest() == '"""+hashlib.sha256(data).hexdigest()+"""'
root = Path('/content/DiceLab')
root.mkdir(exist_ok=True)
os.chdir(root)
zipfile.ZipFile(io.BytesIO(code)).extractall()
def run(*args):
    subprocess.run([sys.executable, '-m', 'dicelab.cloud', *args, '--root', str(out)], check=True)
""")
    md('''## 吞吐测试
每个批量在独立进程测试 35 次更新，剔除 5 次预热。记录每秒对局数、进程最大常驻内存和 PyTorch 峰值显存。''')
    code("""out = root / 'runtime-results'
run('bench')
""")
    md('''## 持久化与正式训练
下面默认挂载自己的 Google Drive，仅写入新实验目录。第一次需要在 Google 授权弹窗中确认。关闭 PERSIST 时，运行时销毁会丢失结果。相同目录只用于同一版实验，代码变更应新建实验目录。''')
    code("""PERSIST = True
if PERSIST:
    from google.colab import drive
    drive.mount('/content/drive')
    out = Path('/content/drive/MyDrive/DiceLab-5d-v1')
    out.mkdir(parents=True, exist_ok=True)
print(out)
""")
    code("""TASKS = ['grid']  # 或 ['full-17']，本次 T4 实测使用 ['always-17', 'none-17', 'full-17']
run(*TASKS)
""")
    md('''## 配对评测、诈唬分析和打包
九组都完成后才做联合评测。离线 CPU 指令也可直接读取 CUDA 保存的权重。''')
    code("""import shutil
if all((out/f'{h}-{s}/final.pt').exists() for h in ['full','two','last'] for s in [17,29,43]):
    run('eval')
for seed in [17,29,43]:
    name = f'full-{seed}'
    model = out/name/'final.pt'
    if model.exists() and not (out/'bluff'/name).exists():
        subprocess.run([sys.executable,'-m','dicelab.bluff','--model',str(model),'--out',str(out/'bluff'/name)],check=True)
if all((out/name/'final.pt').exists() for name in ['always-17','none-17','full-17']):
    from dicelab.gpu_eval import main as gpu_eval
    from dicelab.trigger import run as trigger
    gpu_eval(out)
    trigger(out)
bundle=shutil.make_archive('/content/DiceLab-results','zip',out)
from google.colab import files
files.download(bundle)
""")
    notebook=dict(cells=cells,nbformat=4,nbformat_minor=5,metadata=dict(accelerator='GPU',colab=dict(gpuType='T4'),kernelspec=dict(name='python3',language='python',display_name='Python 3')))
    Path('DiceLab-Colab.ipynb').write_text(json.dumps(notebook,indent=1,ensure_ascii=False))
if __name__=='__main__':build()
