def reserve(used,count,size,items=1):
    if min(used,count,size,items)<0 or used+size>2000000000 or count+items>1120:
        raise RuntimeError('CACHE_CAP_STOP')
    return used+size,count+items
