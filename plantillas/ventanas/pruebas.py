from decimal import Decimal as D
import unittest
from cotizacion import cotizar

class Presupuesto(unittest.TestCase):
    def test_varias_ventanas(self):
        self.assertEqual(cotizar("1,2","1.5",2,100,16),
                         {"metros":D("10.8"),"subtotal":1080,"iva":D("172.8"),"total":D("1252.80")})
    def test_impuesto_cero(self):
        self.assertEqual(cotizar(1,1,1,"0.99",0)["total"],D("3.96"))
    def test_redondeo(self):
        self.assertEqual(cotizar(".001",".004",1,"0.50",0)["subtotal"],D("0.01"))
    def test_descartar(self):
        for i,dato in enumerate((0,-1,"0.5","NaN",101)):
            campos=[1,2,3,4,5]
            campos[i]=dato
            with self.assertRaises(ValueError):cotizar(*campos)

if __name__=="__main__":unittest.main()
