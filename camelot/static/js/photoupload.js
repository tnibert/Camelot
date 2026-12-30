$(document).ready(function(){

    // submit photos via API calls
    $("#uploadphotosform").on('submit', function (e) {

        //stop form submission
        e.preventDefault();
        var submit = document.getElementById("sendupload");
        if (submit.disabled) return;

        // gather data
        var photos = new FormData(this);
        var photofiles = photos.getAll("file");
        var albumid = document.getElementById("albumid").value;
        var csrftoken = getCookie('csrftoken');

        submit.disabled = true;
        document.getElementById("id_file").disabled = true;
        var progress = document.getElementById("uploadprogress");
        var status = document.getElementById("uploadstatus");
        progress.hidden = false;
        status.textContent = "Uploading...";

        // Weight each request by file size, excluding multipart form overhead.
        var total = photofiles.reduce(function (sum, file) {
            return sum + file.size;
        }, 0);
        var uploaded = 0;
        var set_of_promises = photofiles.map(function (file) {
            var previous = 0;
            return uploadPhoto(file, csrftoken, albumid, function (fraction) {
                if (!total) return;
                var sent = Math.floor(file.size * fraction);
                uploaded += sent - previous;
                previous = sent;
                progress.value = Math.floor(100 * uploaded / total);
                status.textContent = uploaded === total
                    ? "Processing photos..."
                    : "Uploading " + progress.value + "%";
            });
        });

        // wait for all uploads to complete
        Promise.all(set_of_promises).then(function(values) {
            // all AJAX requests are successfully finished
            // "values" is array containing AJAX responses of all requests
            console.log("all uploads have finished");
            window.location.href = '/album/' + albumid + '/';
        }).catch(function(reason) {
            // one of the AJAX calls failed
            console.log("A photo failed to upload");
            alert(reason);
            window.location.href = '/album/' + albumid + '/';
        });
    });
});

// probably wont use this but keeping for now
function DuplicateIn() {

  var formInvalid = false;
  $('#register_form input').each(function() {
    if ($(this).val() === '') {
      formInvalid = true;
    }
  });

  if (formInvalid)
    alert('One or Two fields are empty. Please fill up all fields');
}

function uploadPhoto(file, token, album_id, onProgress) {
    return new Promise(function(resolve, reject) {
        var formData = new FormData();
        var xhr = new XMLHttpRequest();

        xhr.upload.onprogress = function (event) {
            if (event.lengthComputable && event.total > 0) {
                onProgress(event.loaded / event.total);
            }
        };
        xhr.upload.onload = function () { onProgress(1); };

        xhr.onreadystatechange = function() {
                if (xhr.readyState === 4) {
                    if (xhr.status === 201) {
                        console.log('successful photo upload');
                        resolve('successful photo upload');
                    } else {
                        console.log('failed to upload photo');
                        console.log(xhr.status);
                        console.log(xhr.responseText);
                        reject('A photo failed to upload: ' + xhr.status);
                    }
                }
            }

        formData.set('image', file);
        xhr.open("POST", '/api/upload/' + album_id);
        xhr.setRequestHeader("X-CSRFToken", token);
        xhr.send(formData);
    });
}
