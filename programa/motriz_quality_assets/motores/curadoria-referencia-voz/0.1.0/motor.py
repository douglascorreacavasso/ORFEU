import re,math
def executar(e,p):
    try:
        if type(e) is not dict or set(e)!={'recortes','autorizado'} or e['autorizado'] is not True or type(e['recortes']) is not list or not 1<=len(e['recortes'])<=12:raise ValueError('contrato/autorizacao')
        fields={'sha','duracao_ativa_s','fala_exclusiva_confirmada','sem_mix_confirmado','locutor_unico_confirmado','ruido_revisado_sem_risco','autorizado'}
        checked=[];rej=[];seen=set()
        for r in e['recortes']:
            if type(r) is not dict or set(r)!=fields or type(r['sha']) is not str or not re.fullmatch('[0-9a-f]{64}',r['sha']) or type(r['duracao_ativa_s']) not in (int,float) or not math.isfinite(r['duracao_ativa_s']) or not 0<=r['duracao_ativa_s']<=120:raise ValueError('metadados de recorte')
            if not all(r[k] in (None,True,False) and (r[k] is None or type(r[k]) is bool) for k in fields-{'sha','duracao_ativa_s'}):raise ValueError('revisao trivalente')
            if r['sha'] in seen:raise ValueError('recorte duplicado')
            seen.add(r['sha'])
            fail=[k for k in sorted(fields-{'sha','duracao_ativa_s'}) if r[k] is not True]
            if r['duracao_ativa_s']<=0:fail.append('fala_ativa_ausente')
            if fail:rej.append({'sha':r['sha'],'motivos':fail})
            else:checked.append(r)
        duration=sum(r['duracao_ativa_s'] for r in checked);reasons=[]
        if rej:reasons.append('referencias_nao_verificadas')
        if duration<10:reasons.append('fala_ativa_total_menor_10s')
        if len(checked)<2:reasons.append('menos_de_dois_recortes_distintos')
        return {'status':'abster' if reasons else 'apto_experimento_nao_certificado','motivos':reasons,'recortes_recusados':rej,'recortes_confirmados':len(checked),'duracao_ativa_confirmada_s':round(duration,6),'identidade_certificada':False,'fidelidade_certificada':False,'limiar':'heuristico_nao_garante_cobertura','inferencia_locutor_executada':False}
    except (ValueError,TypeError,KeyError) as ex:return {'erro':str(ex),'identidade_certificada':False}
