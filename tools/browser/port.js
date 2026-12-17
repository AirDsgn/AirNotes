const desktopURL = new URL(location.href);
    const previousPort = desktopURL.searchParams.get('previousPort');
    if(location.hostname==='localhost' && /^[0-9]{1,5}$/.test(previousPort||'')){
      desktopURL.searchParams.delete('previousPort');
      history.replaceState(history.state,'',desktopURL);
      notify('Порт '+previousPort+' занят. На порту '+location.port+' открылся отдельный каталог. Прежние проекты остались на старом адресе.');
    }
