import unittest
from app import app


class SimpleTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_home_page(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('data:image/png;base64,', res.get_data(as_text=True))

    def test_wrong_captcha(self):
        res = self.client.post('/api/process', data={'captcha': 'WRONG'})
        self.assertEqual(res.status_code, 400)


if __name__ == '__main__':
    unittest.main()