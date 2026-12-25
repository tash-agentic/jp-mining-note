
/// {% set functions %}

// =============
//  Image Utils
// =============

const JPMNImgUtils = (() => {

  const logger = new JPMNLogger("img-utils");

  const modal = document.getElementById("modal");
  const modalImg = document.getElementById("bigimg");

  const dhLeft = document.getElementById("dh_left");
  const dhLeftAudioBtns = document.getElementById("dh_left_audio_buttons");
  const dhRight = document.getElementById("dh_right");
  const dhImgContainer = document.getElementById("dh_img_container");

  const imgClickClassName = "dh-right__img-container--clickable";

  let modalCloseTimer = null;

  // gets the function to activate the modal with the img
  const getActivateModalFunc = function(targetImg) {
    return function() {
      if (modal === null || modalImg === null) {
        return;
      }
      if (modalCloseTimer !== null) {
        clearTimeout(modalCloseTimer);
        modalCloseTimer = null;
      }
      modalImg.className = "modal-img";
      modal.className = "modal";
      modal.style.display = "block";
      modalImg.src = targetImg.src;
    };
  };

  function cardContainsAllTags(tagList) {
    let count = 0;
    for (const t of tagList) {
      if (TAGS_LIST.includes(t)) {
        count += 1;
      }
    }

    return (count === tagList.length);
  }

  function editDisplayImage() {
    let somethingDisplayed = dhImgContainer !== null && dhImgContainer.innerHTML.length > 0;

    // attempts to add image according to the tag
    const addTagsInfo = {{ utils.opt("modules", "img-utils", "add-image-if-contains-tags") }};
    if (!somethingDisplayed && addTagsInfo && dhImgContainer !== null) {
      for (const info of addTagsInfo) {
        const tags = info["tags"];
        const fileName = info["file-name"];

        if (cardContainsAllTags(tags)) {
          const newImg = document.createElement("img");
          newImg.src = fileName;
          dhImgContainer.appendChild(newImg);
          if (dhRight !== null) {
            dhRight.classList.add("dh-right--contains-image");
          }
          if (dhLeftAudioBtns !== null) {
            dhLeftAudioBtns.classList.add("dh-left__audio-buttons--left");
          }
          somethingDisplayed = true;

          break;
        }
      }
    }

    if (somethingDisplayed) {
      // setting up the modal styles and clicking
      const imgList = dhImgContainer.getElementsByTagName("img");

      if (imgList && imgList.length) {
        if (imgList.length >= 2) {
          logger.warn("There are more than 2 images?");
        }

        const image = imgList[0];
        image.classList.add("dh-right__img");

        // only read viewport width and offsetHeight when an image is actually rendered
        // adjusts height even if it's tablet mode because the picture can be tall and skinny
        if (dhLeft !== null && jpmnViewportWidth() > 620) {
          const heightLeft = dhLeft.offsetHeight;
          if (dhRight !== null) {
            dhRight.style.maxHeight = heightLeft + "px";
          }
          image.style.maxHeight = heightLeft + "px";
        }

        image.onclick = getActivateModalFunc(image);
      } else {
        // support for no images here: remove the fade-in / fade-out on text
        logger.debug("No images found. Removing clickable class...");
        dhImgContainer.classList.remove(imgClickClassName);
      }
    }

    // close the modal upon click
    if (modal !== null && modalImg !== null) {
      modal.onclick = function() {
        if (modalCloseTimer !== null) {
          clearTimeout(modalCloseTimer);
        }
        modalImg.classList.add("modal-img__zoom-out");
        modal.classList.add("modal-img__zoom-out");
        modalCloseTimer = setTimeout(function() {
          modal.style.display = "none";
          modalImg.className = "modal-img";
          modal.className = "modal";
          modalCloseTimer = null;
        }, 200);
      };
    }
  }

  function bindPrimaryDefPictureZoom() {
    const primaryDefPicEle = document.getElementById("primary_definition_picture");
    if (primaryDefPicEle === null) {
      return;
    }
    const imgs = primaryDefPicEle.getElementsByTagName("img");
    for (const imgEle of imgs) {
      if (imgEle !== null) {
        imgEle.onclick = getActivateModalFunc(imgEle);
        imgEle.classList.add(imgClickClassName);
      }
    }
  }

  class JPMNImgUtils {
    constructor() {}

    run() {
      editDisplayImage();
      bindPrimaryDefPictureZoom();
    }
  }

  return JPMNImgUtils;

})();

/// {% endset %}


/// {% set run %}

if ({{ utils.opt("modules", "img-utils", "enabled") }}) {
  const imgUtils = new JPMNImgUtils();
  imgUtils.run();
}

/// {% endset %}
