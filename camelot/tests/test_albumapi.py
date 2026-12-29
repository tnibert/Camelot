from django.test import TestCase
from django.contrib.auth.models import User
from django.test.client import RequestFactory
from django.shortcuts import reverse
import json
from json.decoder import JSONDecodeError
from ..controllers.albumcontroller import albumcontroller
from .helperfunctions import complete_add_friends
from ..view.usermgmt import activate_user_no_check


class AlbumAPItests(TestCase):
    def setUp(self):
        self.credentials = {
            'username': 'testuser',
            'email': 'user@test.com',
            'password': 'secret'}
        self.u = User.objects.create_user(**self.credentials)
        self.u.save()
        activate_user_no_check(self.u)

        self.credentials2 = {
            'username': 'testuser2',
            'email': 'user2@test.com',
            'password': 'secret'}
        self.u2 = User.objects.create_user(**self.credentials2)
        self.u2.save()
        activate_user_no_check(self.u2)


        # send login data
        response = self.client.post('', self.credentials, follow=True)

        self.factory = RequestFactory()

        self.albumcontrol = albumcontroller(self.u.id)
        self.albumcontrol2 = albumcontroller(self.u2.id)

    def test_photo_upload(self):
        """
        Test regular usage of photo upload via API
        :return:
        """
        albumid = self.albumcontrol.create_album("album for test", "lalala").id

        with open('camelot/tests/resources/testimage.jpg', 'rb') as f:
            response = self.client.post(reverse("uploadphotoapi", kwargs={'id': albumid}), {'image': f}, enctype="multipart/form-data")

        data = json.loads(response.content.decode('utf-8'))
        self.assertIsNotNone(data['id'])
        self.assertEqual(response.status_code, 201)

    def test_photo_upload_non_image(self):
        """
        Test upload of code via photo upload API, should not work
        todo: manually test
        :return:
        """
        albumid = self.albumcontrol.create_album("album for test", "lalala").id

        with open('camelot/tests/resources/notanimage.jpg', 'rb') as f:
            with self.assertRaises(Exception):
                response = self.client.post(reverse("uploadphotoapi", kwargs={'id': albumid}), {'image': f},
                                        enctype="multipart/form-data")

    def test_photo_description_update(self):
        """
        Test regular usage of photo description update via API
        :return:
        """
        seconddesc = "this is the second description"
        payload = {"description": seconddesc}

        # set up test
        albumid = self.albumcontrol.create_album("album for test2", "lalala").id
        with open('camelot/tests/resources/testimage.jpg', 'rb') as f:
            newphoto = self.albumcontrol.add_photo_to_album(albumid, "this is the first description", f)

        # send request
        response = self.client.post(reverse("updatephotodescapi", kwargs={'photoid': newphoto.id}),
                                    json.dumps(payload),
                                    content_type="application/json")

        # checks
        newphoto.refresh_from_db()
        self.assertEqual(response.status_code, 204)
        assert newphoto.description == seconddesc

    def test_photo_description_update_missing_photo(self):
        response = self.client.post(
            reverse("updatephotodescapi", kwargs={"photoid": 0}),
            {"description": "updated"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)

    def test_photo_description_update_by_viewer(self):
        complete_add_friends(self.u.id, self.u2.id)
        album = self.albumcontrol2.create_album("Shared album", "")
        self.assertTrue(self.albumcontrol.has_permission_to_view(album))
        with open("camelot/tests/resources/testimage.jpg", "rb") as image:
            photo = self.albumcontrol2.add_photo_to_album(album.id, "original", image)

        response = self.client.post(
            reverse("updatephotodescapi", kwargs={"photoid": photo.id}),
            {"description": "updated"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)
        photo.refresh_from_db()
        self.assertEqual(photo.description, "original")

    def test_photo_description_sql_injection(self):
        """
        Test SQL injection via photo description update in API
        :return:
        todo: manually test
        """
        injectstr = "; update from camelot_photo set description='oh hai';"
        payload = {"description": injectstr}

        # set up test
        albumid = self.albumcontrol.create_album("album sql inject test", "lalala").id
        # todo: set album to public
        with open('camelot/tests/resources/testimage.jpg', 'rb') as f:
            newphoto = self.albumcontrol.add_photo_to_album(albumid, "this is the first description", f)
            secondphoto = self.albumcontrol.add_photo_to_album(albumid, "this is the second description", f)

        # send request
        response = self.client.post(reverse("updatephotodescapi", kwargs={'photoid': newphoto.id}),
                                    json.dumps(payload),
                                    content_type="application/json")

        # checks
        newphoto.refresh_from_db()
        assert newphoto.description == "; update from camelot_photo set description=&#x27;oh hai&#x27;;"
        assert secondphoto.description == "this is the second description";

    def test_photo_description_aslan(self):
        """
        Failed to upload "aslan" as description from js front end
        Testing in unit test to isolate issue - seems to work in back end testing
        :return:
        """
        str = "aslan"
        payload = {"description": str}

        # set up test
        albumid = self.albumcontrol.create_album("album", "lalala").id
        with open('camelot/tests/resources/testimage.jpg', 'rb') as f:
            newphoto = self.albumcontrol.add_photo_to_album(albumid, "", f)

        # send request
        response = self.client.post(reverse("updatephotodescapi", kwargs={'photoid': newphoto.id}),
                                    json.dumps(payload),
                                    content_type="application/json")

        # checks
        newphoto.refresh_from_db()
        self.assertEqual(response.status_code, 204)
        assert newphoto.description == str

    def test_get_albums(self):
        """
        Test the getalbumsapi api call
        """
        # u2 adds two albums, not public (by default)
        self.albumcontrol2.create_album("test1", "testdesc1")
        self.albumcontrol2.create_album("test2", "testdesc2")

        # u requests albums
        response = self.client.get(reverse("getalbumsapi", kwargs={'userid': self.u2.id}))
        self.assertEqual(response.status_code, 200)

        # assert content, no albums
        data = json.loads(response.content.decode('utf-8'))

        self.assertEqual(data['albums'], [])

        # complete add friends
        complete_add_friends(self.u.id, self.u2.id)

        # u requests albums
        response = self.client.get(reverse("getalbumsapi", kwargs={'userid': self.u2.id}))
        self.assertEqual(response.status_code, 200)

        # assert content, 2 albums
        data = json.loads(response.content.decode('utf-8'))

        self.assertEqual(data['albums'][0]['name'], 'test1')
        self.assertEqual(data['albums'][0]['description'], 'testdesc1')
        self.assertEqual(data['albums'][1]['name'], 'test2')
        self.assertEqual(data['albums'][1]['description'], 'testdesc2')

    def test_get_photos(self):
        """
        Test the get photos for album api call
        :return:
        """
        # create an album for u2, u will request it
        testalbum = self.albumcontrol2.create_album("test1", "testgetphotos")

        # create friendship
        complete_add_friends(self.u.id, self.u2.id)

        # add photos to album
        with open('camelot/tests/resources/testimage.jpg', 'rb') as fi:
            testphoto = self.albumcontrol2.add_photo_to_album(testalbum.id, "generic description", fi)
            testphoto2 = self.albumcontrol2.add_photo_to_album(testalbum.id, "generic description", fi)

        # make api call
        response = self.client.get(reverse("getphotosapi", kwargs={'id': testalbum.id}))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf-8'))

        # confirm accuracy
        # datetime text format: 2019-03-13T09:18:15.628Z
        self.assertEqual(data['photos'], [{'id': testphoto.id, 'description': testphoto.description, 'pub_date': testphoto.pub_date.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]+'Z', 'type': testphoto.imgtype},
                                          {'id': testphoto2.id, 'description': testphoto2.description, 'pub_date': testphoto2.pub_date.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]+'Z', 'type': testphoto2.imgtype}])

    def test_get_photos_invalid_post(self):
        """
        Test the get photos for album api call, make a post request
        Should not succeed
        """

        # create an album for u2, u will request it
        testalbum = self.albumcontrol2.create_album("test1", "testgetphotos")

        # create friendship
        complete_add_friends(self.u.id, self.u2.id)

        # add photos to album
        with open('camelot/tests/resources/testimage.jpg', 'rb') as fi:
            testphoto = self.albumcontrol2.add_photo_to_album(testalbum.id, "generic description", fi)

        # make api call
        response = self.client.post(reverse("getphotosapi", kwargs={'id': testalbum.id}))
        self.assertEqual(response.status_code, 404)
        self.assertRaises(JSONDecodeError, json.loads, response.content.decode('utf-8'))

    def test_get_photos_permission_violation(self):
        """
        Test the get photos for album api call
        Attempt to access album without permissions to view
        :return:
        """

        # create an album for u2, u will request it
        testalbum = self.albumcontrol2.create_album("test1", "testgetphotos")

        # add photos to album
        with open('camelot/tests/resources/testimage.jpg', 'rb') as fi:
            testphoto = self.albumcontrol2.add_photo_to_album(testalbum.id, "generic description", fi)

        # make api call
        response = self.client.get(reverse("getphotosapi", kwargs={'id': testalbum.id}))
        self.assertEqual(response.status_code, 404)

    def test_rename_album(self):
        """
        Test API endpoint to rename an album
        :return:
        """
        pass

    def test_rename_album_bad_permissions(self):
        pass
