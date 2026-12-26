#!/usr/bin/env python3
"""The setup window as a program that needs no Python:  python3 ci/setup_app.py VERSION      -> package/ReaPertino-Setup-...
For the system it runs on. Needs dist/ (build.py), Pillow and PyInstaller. At the end the program installs the theme into an empty folder and out again."""
import os,platform,re,shutil,subprocess,sys,tempfile
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));os.chdir(ROOT)
APP='ReaPertino Setup'
def name():
    if sys.platform=='win32': return 'ReaPertino-Setup-Windows.exe'
    if sys.platform=='darwin': return f'ReaPertino-Setup-Mac-{"AppleSilicon" if platform.machine()=="arm64" else "Intel"}.zip'
    return f'ReaPertino-Setup-Linux-{platform.machine()}'
def main(version):
    if not os.path.isdir('dist/ColorThemes'): sys.exit('run build.py first')
    number=version.removeprefix('v');os.makedirs('package',exist_ok=True);out='package/'+name()
    with tempfile.TemporaryDirectory() as t:
        with open(t+'/version.txt','w') as f: f.write(number)
        data=[(f'{ROOT}/{d}',d) for d in('dist','scripts')]+[(f'{ROOT}/menus/reapertino_control_bar_state.lua','menus')]+[(f'{ROOT}/setup/{f}.png','setup') for f in('dark13','classic','icon')]+[(t+'/version.txt','setup'),(ROOT+'/LICENSE','.'),(ROOT+'/NOTICE.md','.')]
        c=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--log-level','WARN','--windowed','--name',APP,'--icon',ROOT+'/setup/icon.png','--paths',ROOT,'--distpath',t+'/out','--workpath',t+'/work','--specpath',t,'--exclude-module','PIL']
        if sys.platform=='darwin': c+=['--osx-bundle-identifier','io.github.mtunix.reapertino.setup']          # a real app, a single file would unpack itself at each start
        else: c+=['--onefile']
        for a,b in data: c+=['--add-data',f'{a}{os.pathsep}{b}']
        subprocess.run(c+[ROOT+'/setup/window.py'],check=True);exe=f'{t}/out/{APP}'
        if sys.platform=='darwin':
            app=exe+'.app';p=app+'/Contents/Info.plist'
            for k in('CFBundleShortVersionString','CFBundleVersion'): subprocess.run(['plutil','-replace',k,'-string',re.match(r'[\d.]*',number)[0] or '0',p],check=True)
            subprocess.run(['codesign','--force','--deep','--sign','-',app],check=True);subprocess.run(['codesign','--verify','--deep','--strict',app],check=True)
            subprocess.run(['ditto','-c','-k','--keepParent',app,out],check=True)
            subprocess.run(['ditto','-x','-k',out,t+'/again'],check=True);exe=f'{t}/again/{APP}.app/Contents/MacOS/{APP}'          # what the user unpacks
        else: shutil.copy(exe+('.exe' if sys.platform=='win32' else ''),out);exe=out
        p=subprocess.run([os.path.abspath(exe),'--check',t+'/check.txt'],timeout=300);said=open(t+'/check.txt',encoding='utf-8').read() if os.path.exists(t+'/check.txt') else 'it wrote nothing'
        print(said)
        if p.returncode or not said.endswith('OK\n') or f'version {number}' not in said: sys.exit(f'{out} does not work ({p.returncode})')
    print(out,os.path.getsize(out)//1024,'KB')
if __name__=='__main__': main(sys.argv[1])
