"""Entrenamiento contrastivo sobre las huellas ya extraídas. No se toca la red."""
import numpy as np

def norm(x):
    return x / np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-10)

def perdida(X,objetivo,logw,tau=0.07,reg=0.0005):
    # Similitud coseno ponderada entre todas las parejas, excepto la diagonal.
    Z=norm(X*np.exp(logw/2))
    s=(Z@Z.T)/tau
    np.fill_diagonal(s,-1e6)
    s=s-s.max(axis=1,keepdims=True)
    p=np.exp(s)
    sumas=p.sum(axis=1,keepdims=True)
    p/=sumas
    activas=objetivo.sum(axis=1,keepdims=True)>0
    n=activas.sum()
    loss=-(objetivo*(s-np.log(sumas))).sum()/n + reg*.5*logw@logw
    G=(p-objetivo)*activas/(n*tau)
    B=(G+G.T)@Z
    E=Z*B
    grad=.5*(E-Z**2*E.sum(axis=1,keepdims=True)).sum(axis=0)+reg*logw
    return loss,grad

def ajustar(X,y,epocas=20):
    X=X.astype('float32')
    objetivo=(y[:,None]==y[None,:]).astype('float32')
    np.fill_diagonal(objetivo,0)
    objetivo/=np.maximum(1,objetivo.sum(axis=1,keepdims=True))
    logw=np.zeros(X.shape[1],dtype=X.dtype)
    m=np.zeros_like(logw)
    v=np.zeros_like(logw)
    for t in range(1,epocas+1):
        loss,g=perdida(X,objetivo,logw)
        m=.9*m+.1*g
        v=.999*v+.001*g*g
        logw-=.05*(m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1e-8)
    return np.exp(logw/2)

def test_grad():
    rng=np.random.default_rng(42)
    X=rng.normal(size=(6,12))
    y=np.array([0,0,1,1,1,2])
    t=(y[:,None]==y[None,:]).astype(float); np.fill_diagonal(t,0)
    t/=np.maximum(1,t.sum(axis=1,keepdims=True))
    w=rng.normal(size=X.shape[1])
    val,g=perdida(X,t,w)
    eps=1e-6
    numerical=np.array([(perdida(X,t,w+d)[0]-perdida(X,t,w-d)[0])/(2*eps) for d in np.eye(len(w))*eps])
    np.testing.assert_allclose(g,numerical,rtol=1e-5,atol=1e-7)
