def approved(result,base,h):
    if result.get('base_sha')!=base or result.get('package_sha256')!=h or result.get('hash')!=h or result.get('sandbox_mode')!='docker-readonly-nonet':
        raise ValueError('sandbox attestation mismatch')
    return result.get('status')=='passed' and result.get('ok') is True
