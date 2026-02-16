import os,sys,ftplib
def list_recursive(ftp,remote_path,prefix=''):
    try:
        try: facts=list(ftp.mlsd(remote_path))
        except (ftplib.error_perm,AttributeError): facts=None
        if facts:
            for name,fact in facts:
                if name in ('.','..'): continue
                if fact.get('type','file')=='dir':
                    print(prefix+'[DIR]  '+name)
                    list_recursive(ftp,(remote_path+'/'+name).replace('//','/'),prefix+'  ')
                else: print(prefix+'       '+name)
            return
        lines=[]
        ftp.retrlines('LIST '+remote_path,lines.append)
        for line in lines:
            p=line.split(None,8)
            if len(p)<9: continue
            name=p[8]
            if name in ('.','..'): continue
            full=remote_path.rstrip('/')+'/'+name
            if line.startswith('d'):
                print(prefix+'[DIR]  '+name)
                list_recursive(ftp,full,prefix+'  ')
            else: print(prefix+'       '+name)
    except ftplib.error_perm as e: print(prefix+'  (error: '+str(e)+')')
def main():
    h=os.environ.get('FTP_SERVER') or os.environ.get('FTP_HOST')
    u=os.environ.get('FTP_USER')
    p=os.environ.get('FTP_PASS')
    if not all([h,u,p]):
        print('Missing env: FTP_SERVER, FTP_USER, FTP_PASS',file=sys.stderr)
        sys.exit(1)
    paths=['/findtorontoevents.ca/rapid_validation/','/findtorontoevents.ca/rapid-validation/','/findtorontoevents.ca/rapid-validator-KIMI CODE_Feb152026/','/htdocs/rapid_validation/api/']
    try: ftp=ftplib.FTP(h,u,p); ftp.encoding='utf-8'
    except Exception as e: print('Connection failed:',e,file=sys.stderr); sys.exit(1)
    print('Connected to',h); print()
    for r in paths:
        print('='*60); print('REMOTE PATH:',r); print('='*60)
        try: list_recursive(ftp,r.rstrip('/') or '/')
        except ftplib.error_perm as e: print('  (not found or not listable:',e,')')
        except Exception as e: print('  (error:',e,')')
        print()
    try: ftp.quit()
    except: ftp.close()
    print('Done.')
if __name__=='__main__': main()
