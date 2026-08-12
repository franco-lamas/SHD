import SHDA

host = 81#Mismos numeros de broker que PyHomeBroker
dni = ""
user = ""
password = ""
comitente=#Numero de comitente, no pude traerlo automatico


hb=SHDA.SHDA(host,dni,user,password)

print(hb.get_bluechips("24hs", include_depth=True))#Parametros: 24hs,spot. include_depth agrega bid_depth/ask_depth.
print(hb.get_MERVAL())#Sin paramentros, trae los indices BYMA
