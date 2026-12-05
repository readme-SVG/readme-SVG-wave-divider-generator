import unittest

from api.index import app


class WaveApiInputParsingTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_wave_handles_invalid_numeric_values_with_defaults(self):
        response = self.client.get(
            "/wave?width=oops&height=nope&amplitude=nanx&frequency=bad&layers=none&opacity=oops&speed=oops"
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn('viewBox="0 0 1200 80"', body)

    def test_wave_rejects_invalid_colors_and_uses_safe_defaults(self):
        response = self.client.get(
            "/wave?color_top=not-a-color&color_bottom=xyz&text_color=12&text_stroke_color=%23zzzzzz"
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn('fill="#161b22"', body)

    def test_wave_supports_relaxed_boolean_values(self):
        response = self.client.get("/wave?gradient=1&mirror=yes&animate=on")

        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn('<linearGradient id="wg"', body)
        self.assertIn('fill="url(#wg)"', body)
        self.assertIn('<animate attributeName="d"', body)


class WaveApiRegressionTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_text_is_safe_and_produces_valid_xml(self):
        import xml.etree.ElementTree as ET

        payload = '<script>&"\x00\x01\ufffe Hello'
        response = self.client.get('/wave', query_string={'text': payload})
        root = ET.fromstring(response.data)
        texts = root.findall('{http://www.w3.org/2000/svg}text')
        self.assertEqual(texts[0].text, '<script>&" Hello')
        self.assertIn('sandbox', response.headers['Content-Security-Policy'])
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')

    def test_all_types_generate_valid_compatible_animated_paths(self):
        import re
        import xml.etree.ElementTree as ET

        for wave_type in ('smooth', 'sine', 'bump', 'zigzag', 'triangle'):
            for flip in ('true', 'false'):
                with self.subTest(wave_type=wave_type, flip=flip):
                    response = self.client.get('/wave', query_string={
                        'type': wave_type, 'flip': flip, 'animate': 'true',
                        'mirror': 'true', 'layers': '3', 'gradient': 'true',
                    })
                    self.assertEqual(response.status_code, 200)
                    root = ET.fromstring(response.data)
                    paths = root.findall('.//{http://www.w3.org/2000/svg}path')
                    self.assertEqual(len(paths), 4)
                    for path in paths:
                        animation = path.find('{http://www.w3.org/2000/svg}animate')
                        self.assertIsNotNone(animation)
                        commands = re.findall(r'[MLCZ]', path.attrib['d'])
                        for frame in animation.attrib['values'].split(';'):
                            self.assertEqual(commands, re.findall(r'[MLCZ]', frame))

    def test_nonfinite_and_out_of_range_inputs(self):
        import xml.etree.ElementTree as ET

        response = self.client.get('/wave', query_string={
            'width': '-5', 'height': '9999', 'amplitude': 'nan',
            'frequency': 'inf', 'opacity': '-inf', 'text_x': 'nan',
        })
        root = ET.fromstring(response.data)
        self.assertEqual(root.attrib['viewBox'], '0 0 200 200')
        self.assertNotIn('nan', response.get_data(as_text=True).lower())

    def test_triangle_flip_inverts_the_wave(self):
        import xml.etree.ElementTree as ET

        def first_path(flip):
            response = self.client.get('/wave', query_string={'type': 'triangle', 'flip': flip})
            return ET.fromstring(response.data).find('.//{http://www.w3.org/2000/svg}path').attrib['d']

        self.assertTrue(first_path('false').startswith('M 0.00 60.00'))
        self.assertTrue(first_path('true').startswith('M 0.00 20.00'))


if __name__ == "__main__":
    unittest.main()
